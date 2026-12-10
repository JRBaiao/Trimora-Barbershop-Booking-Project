/** Types mirroring the Django REST API serializers (backend/apps/<app>/serializers.py). */

export interface Service {
  id: number;
  name: string;
  slug: string;
  description: string;
  /** Decimal string in euros, e.g. "25.00". */
  price: string;
  duration_minutes: number;
  image_url: string | null;
  is_featured: boolean;
}

export interface ServiceSummary {
  id: number;
  name: string;
  price: string;
  duration_minutes: number;
}

export interface Barber {
  id: number;
  full_name: string;
  slug: string;
  title: string;
  bio: string;
  photo_url: string | null;
  years_experience: number;
  specialties: string[];
  services: ServiceSummary[];
  /** Weekdays the barber can be booked, 0 = Monday … 6 = Sunday. */
  working_days: number[];
}

export interface OpeningHoursEntry {
  day_of_week: number;
  day_name: string;
  is_closed: boolean;
  open_time: string | null;
  close_time: string | null;
}

export type SocialNetwork = "instagram" | "facebook" | "tiktok";

export interface BusinessSettings {
  name: string;
  tagline: string;
  address_line: string;
  postal_code: string;
  city: string;
  country: string;
  full_address: string;
  maps_url: string;
  email: string;
  phone: string;
  timezone: string;
  currency: string;
  social_links: Partial<Record<SocialNetwork, string>>;
  opening_hours: OpeningHoursEntry[];
  cancellation_policy: string;
  cancellation_notice_hours: number;
  slot_interval_minutes: number;
  booking_window_days: number;
  min_booking_notice_minutes: number;
  data_retention_days: number;
}

export interface Slot {
  /** ISO 8601 with the shop's UTC offset. */
  start: string;
  end: string;
  /** Local shop time, "HH:MM". */
  time: string;
  barber_ids: number[];
}

export interface Availability {
  date: string;
  timezone: string;
  service: ServiceSummary;
  barber: number | null;
  slots: Slot[];
}

export interface AppointmentRequest {
  service: number;
  barber: number | null;
  start: string;
  customer_name: string;
  customer_email: string;
  customer_phone: string;
  notes: string;
  accept_policy: boolean;
  idempotency_key: string;
  website?: string;
}

export interface AppointmentConfirmation {
  reference: string;
  status: "CONFIRMED" | "COMPLETED" | "CANCELLED" | "NO_SHOW";
  service: { id: number; name: string };
  barber: { id: number; full_name: string; title: string };
  start: string;
  end: string;
  timezone: string;
  duration_minutes: number;
  price: string;
  currency: string;
  customer: { name: string; email: string; phone: string };
  notes: string;
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    fields: Record<string, string[]>;
  };
}

// ---- Customer accounts (backend/apps/accounts) ------------------------------

export interface Customer {
  name: string;
  email: string;
  phone: string;
}

/** Who is logged in. A CSRF token comes with it for signed-in customers. */
export interface SessionInfo {
  customer: Customer | null;
  csrf_token: string | null;
}

export interface RegisterRequest {
  name: string;
  email: string;
  phone: string;
  password: string;
  accept_privacy: boolean;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface ProfileUpdateRequest {
  name: string;
  email: string;
  phone: string;
  /** Needed only when the email address (the log-in) changes. */
  current_password?: string;
}

export interface ChangePasswordRequest {
  current_password: string;
  new_password: string;
}

export interface PasswordResetConfirmRequest {
  uid: string;
  token: string;
  password: string;
}

/** The logged-in customer's own appointments. */
export interface MyAppointments {
  /** Confirmed and not over yet, soonest first. */
  upcoming: AppointmentConfirmation[];
  /** Everything else (completed, cancelled, missed), most recent first. */
  past: AppointmentConfirmation[];
}
