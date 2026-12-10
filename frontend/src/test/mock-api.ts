import { vi } from "vitest";

import type {
  AppointmentConfirmation,
  AppointmentRequest,
  Availability,
  Barber,
  BusinessSettings,
  Customer,
  MyAppointments,
  Service,
  SessionInfo,
  Slot,
} from "@/lib/types";

/** Test data shaped exactly like the Django API's responses. */

export const services: Service[] = [
  {
    id: 1,
    name: "Classic Haircut",
    slug: "classic-haircut",
    description: "A precise scissor and clipper cut, finished with a hot towel.",
    price: "25.00",
    duration_minutes: 30,
    image_url: null,
    is_featured: true,
  },
  {
    id: 2,
    name: "Beard Trim",
    slug: "beard-trim",
    description: "Shape, line-up and conditioning oil.",
    price: "15.00",
    duration_minutes: 20,
    image_url: null,
    is_featured: false,
  },
];

const summary = ({ id, name, price, duration_minutes }: Service) => ({ id, name, price, duration_minutes });

const EVERY_DAY = [0, 1, 2, 3, 4, 5, 6];

export const barbers: Barber[] = [
  {
    id: 10,
    full_name: "Marco Ferreira",
    slug: "marco-ferreira",
    title: "Master Barber",
    bio: "Founder of Trimora.",
    photo_url: null,
    years_experience: 16,
    specialties: ["Scissor cuts"],
    services: services.map(summary),
    working_days: EVERY_DAY,
  },
  {
    id: 11,
    full_name: "Liam De Smet",
    slug: "liam-de-smet",
    title: "Senior Barber",
    bio: "Fades and textures.",
    photo_url: null,
    years_experience: 9,
    specialties: ["Skin fades"],
    services: [summary(services[0])],
    working_days: EVERY_DAY,
  },
];

export const settings: BusinessSettings = {
  name: "Trimora",
  tagline: "Precision grooming",
  address_line: "Rue de Flandre 42",
  postal_code: "1000",
  city: "Brussels",
  country: "Belgium",
  full_address: "Rue de Flandre 42, 1000 Brussels, Belgium",
  maps_url: "https://www.openstreetmap.org/",
  email: "hello@trimora.example",
  phone: "+32 2 123 45 67",
  timezone: "Europe/Brussels",
  currency: "EUR",
  social_links: { instagram: "https://instagram.com/trimora" },
  opening_hours: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"].map((day_name, day) => ({
    day_of_week: day,
    day_name,
    is_closed: false,
    open_time: "09:00",
    close_time: "18:00",
  })),
  cancellation_policy: "Please cancel at least 24 hours in advance.",
  cancellation_notice_hours: 24,
  slot_interval_minutes: 15,
  booking_window_days: 60,
  min_booking_notice_minutes: 60,
  data_retention_days: 730,
};

export function slotsFor(date: string, times = ["10:00", "10:30", "14:00", "17:30"]): Slot[] {
  return times.map((time) => {
    const [hours, minutes] = time.split(":").map(Number);
    const end = new Date(Date.UTC(2000, 0, 1, hours, minutes + 30));
    const endTime = `${String(end.getUTCHours()).padStart(2, "0")}:${String(end.getUTCMinutes()).padStart(2, "0")}`;
    return {
      start: `${date}T${time}:00+01:00`,
      end: `${date}T${endTime}:00+01:00`,
      time,
      barber_ids: [10, 11],
    };
  });
}

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

export function errorResponse(status: number, code: string, message: string, fields: Record<string, string[]> = {}) {
  return json({ error: { code, message, fields } }, status);
}

export function confirmationFor(request: AppointmentRequest): AppointmentConfirmation {
  const service = services.find((item) => item.id === request.service) ?? services[0];
  const barber = barbers.find((item) => item.id === request.barber) ?? barbers[0];
  return {
    reference: "TRM-K7Q2M9XP",
    status: "CONFIRMED",
    service: { id: service.id, name: service.name },
    barber: { id: barber.id, full_name: barber.full_name, title: barber.title },
    start: request.start,
    end: request.start.replace("T10:00", "T10:30"),
    timezone: "Europe/Brussels",
    duration_minutes: service.duration_minutes,
    price: service.price,
    currency: "EUR",
    customer: { name: request.customer_name, email: request.customer_email, phone: request.customer_phone },
    notes: request.notes,
  };
}

/** The one customer account the mock backend knows. */
export const customer: Customer = { name: "Jan Peeters", email: "jan@example.com", phone: "+32 470 12 34 56" };
export const customerPassword = "a-Strong-passw0rd!";
/** The token in a valid password reset link. */
export const goodResetToken = "good-token";

export const myAppointments: MyAppointments = {
  upcoming: [
    {
      ...confirmationFor({
        service: 1,
        barber: 10,
        start: "2030-03-05T10:00:00+01:00",
        customer_name: customer.name,
        customer_email: customer.email,
        customer_phone: customer.phone,
        notes: "",
        accept_policy: true,
        idempotency_key: "11111111-1111-4111-8111-111111111111",
      }),
      reference: "TRM-UPC0M1NG",
    },
  ],
  past: [
    {
      ...confirmationFor({
        service: 2,
        barber: 11,
        start: "2024-01-09T10:00:00+01:00",
        customer_name: customer.name,
        customer_email: customer.email,
        customer_phone: customer.phone,
        notes: "",
        accept_policy: true,
        idempotency_key: "22222222-2222-4222-8222-222222222222",
      }),
      reference: "TRM-PASTV1S1",
      status: "COMPLETED",
    },
  ],
};

type BookingHandler = (request: AppointmentRequest, attempt: number) => Response;

/**
 * Install a fetch mock that answers like the backend. Returns the recorded
 * booking requests and availability lookups so tests can assert on them.
 * With `loggedIn`, the customer account above starts logged in.
 */
export function installMockApi({ onBook, loggedIn = false }: { onBook?: BookingHandler; loggedIn?: boolean } = {}) {
  const bookings: AppointmentRequest[] = [];
  const availabilityRequests: URL[] = [];
  let current: Customer | null = loggedIn ? customer : null;
  let accountPassword = customerPassword;
  let tokens = 0;
  const session = (): SessionInfo => ({ customer: current, csrf_token: current ? `token-${++tokens}` : null });

  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input), "http://localhost");
    const method = init?.method ?? "GET";
    const path = url.pathname;
    const body = () => JSON.parse(String(init?.body)) as Record<string, unknown>;

    if (path.startsWith("/api/v1/account/")) {
      const route = `${method} ${path.slice("/api/v1/account".length)}`;
      switch (route) {
        case "GET /session/":
          return json(session());
        case "GET /csrf/":
          return json({ csrf_token: `token-${++tokens}` });
        case "POST /login/": {
          const { email, password } = body();
          if (String(email).toLowerCase() !== customer.email || password !== accountPassword) {
            return errorResponse(400, "invalid_credentials", "The email address or password is incorrect.");
          }
          current = customer;
          return json(session());
        }
        case "POST /register/": {
          const { name, email, phone } = body() as Record<string, string>;
          if (email.toLowerCase() === customer.email) {
            return errorResponse(400, "validation_error", "Please correct the highlighted fields.", {
              email: ["An account with this email address already exists. Log in, or reset your password."],
            });
          }
          current = { name, email: email.toLowerCase(), phone };
          return json(session(), 201);
        }
        case "POST /logout/":
          current = null;
          return json({ customer: null, csrf_token: `token-${++tokens}` });
        case "GET /appointments/":
          return current
            ? json(myAppointments)
            : errorResponse(403, "not_authenticated", "Authentication is required.");
        case "PUT /profile/": {
          if (!current) return errorResponse(403, "not_authenticated", "Authentication is required.");
          const { name, email, phone, current_password } = body() as Record<string, string>;
          const newEmail = email.trim().toLowerCase();
          if (newEmail !== current.email && current_password !== accountPassword) {
            return errorResponse(400, "validation_error", "Please correct the highlighted fields.", {
              current_password: ["Your password is incorrect."],
            });
          }
          current = { name, email: newEmail, phone };
          return json(session());
        }
        case "POST /password/": {
          if (!current) return errorResponse(403, "not_authenticated", "Authentication is required.");
          const { current_password, new_password } = body() as Record<string, string>;
          if (current_password !== accountPassword) {
            return errorResponse(400, "validation_error", "Please correct the highlighted fields.", {
              current_password: ["Your password is incorrect."],
            });
          }
          if (new_password === "password1234") {
            return errorResponse(400, "validation_error", "Please correct the highlighted fields.", {
              new_password: ["This password is too common."],
            });
          }
          accountPassword = new_password;
          return json(session());
        }
        case "POST /delete/":
          if (!current) return errorResponse(403, "not_authenticated", "Authentication is required.");
          if (body().password !== accountPassword) {
            return errorResponse(400, "validation_error", "Please correct the highlighted fields.", {
              password: ["Your password is incorrect."],
            });
          }
          current = null;
          return json({ customer: null, csrf_token: `token-${++tokens}` });
        case "POST /password-reset/":
          return json({ detail: "If there is an account for this email address, we've sent it a link to choose a new password." });
        case "POST /password-reset/confirm/":
          if (body().token !== goodResetToken) {
            return errorResponse(
              400,
              "invalid_reset_link",
              "This password reset link is invalid or has expired. Please request a new one.",
            );
          }
          current = customer;
          return json(session());
      }
    }

    if (method === "POST" && path === "/api/v1/appointments/") {
      const request = JSON.parse(String(init?.body)) as AppointmentRequest;
      bookings.push(request);
      return onBook ? onBook(request, bookings.length) : json(confirmationFor(request), 201);
    }
    if (path === "/api/v1/business/settings/") return json(settings);
    if (path === "/api/v1/services/") return json(services);
    if (path === "/api/v1/barbers/") {
      const service = Number(url.searchParams.get("service"));
      return json(service ? barbers.filter((barber) => barber.services.some((item) => item.id === service)) : barbers);
    }
    const barberAvailability = path.match(/^\/api\/v1\/barbers\/(\d+)\/availability\/$/);
    if (path === "/api/v1/availability/" || barberAvailability) {
      availabilityRequests.push(url);
      const date = url.searchParams.get("date") ?? "";
      const service = services.find((item) => item.id === Number(url.searchParams.get("service"))) ?? services[0];
      const body: Availability = {
        date,
        timezone: "Europe/Brussels",
        service: summary(service),
        barber: barberAvailability ? Number(barberAvailability[1]) : null,
        slots: slotsFor(date),
      };
      return json(body);
    }
    return errorResponse(404, "not_found", "Not found.");
  });

  vi.stubGlobal("fetch", fetchMock);
  return { fetchMock, bookings, availabilityRequests };
}
