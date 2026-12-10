import { screen, waitFor, within } from "@testing-library/react";
import type { UserEvent } from "@testing-library/user-event";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";

import { errorResponse, installMockApi } from "@/test/mock-api";
import { preloadPages, renderApp } from "@/test/render";

const PAYMENT_NOTICE = "No online payment is required. You will pay directly at the barbershop after your appointment.";

beforeAll(preloadPages, 30_000);

afterEach(() => {
  vi.unstubAllGlobals();
});

async function expectStep(title: string) {
  return screen.findByRole("heading", { level: 2, name: title }, { timeout: 3000 });
}

async function chooseServiceBarberAndTime(user: UserEvent, { barber = /Any available barber/ } = {}) {
  await expectStep("Choose your service");
  await user.click(await screen.findByRole("radio", { name: /Classic Haircut/ }));
  await user.click(screen.getByRole("button", { name: "Continue" }));

  await expectStep("Choose your barber");
  await user.click(await screen.findByRole("radio", { name: barber }));
  await user.click(screen.getByRole("button", { name: "Continue" }));

  await expectStep("Pick a date & time");
  await user.click(screen.getByRole("button", { name: /^Today,/ }));
  await user.click(await screen.findByRole("radio", { name: "10:00" }));
  await user.click(screen.getByRole("button", { name: "Continue" }));
}

async function fillDetails(user: UserEvent) {
  await expectStep("Your details");
  await user.type(screen.getByLabelText("Full name"), "Jan Peeters");
  await user.type(screen.getByLabelText("Email address"), "jan@example.com");
  await user.type(screen.getByLabelText("Phone number"), "+32 470 12 34 56");
  await user.click(screen.getByRole("checkbox"));
  await user.click(screen.getByRole("button", { name: "Review booking" }));
}

describe("booking flow", () => {
  it("books an appointment end to end and shows the confirmation", async () => {
    const { bookings, availabilityRequests } = installMockApi();
    const { user } = renderApp("/book");

    await chooseServiceBarberAndTime(user);
    expect(availabilityRequests[0].pathname).toBe("/api/v1/availability/");
    expect(availabilityRequests[0].searchParams.get("service")).toBe("1");

    await fillDetails(user);

    const review = within((await expectStep("Review & confirm")).closest("section")!);
    expect(review.getByText(PAYMENT_NOTICE)).toBeInTheDocument();
    expect(review.getByText("Jan Peeters")).toBeInTheDocument();
    expect(review.getByText("First available barber")).toBeInTheDocument();
    expect(review.getByText("€25")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Confirm booking" }));

    expect(
      await screen.findByRole("heading", { level: 1, name: /You're booked in, Jan/ }, { timeout: 3000 }),
    ).toBeInTheDocument();
    expect(screen.getAllByText("TRM-K7Q2M9XP").length).toBeGreaterThan(0);
    expect(screen.getByText(PAYMENT_NOTICE)).toBeInTheDocument();

    expect(bookings).toHaveLength(1);
    expect(bookings[0]).toMatchObject({
      service: 1,
      barber: null,
      customer_name: "Jan Peeters",
      customer_email: "jan@example.com",
      customer_phone: "+32 470 12 34 56",
      accept_policy: true,
      website: "",
    });
    expect(bookings[0].start).toMatch(/T10:00:00\+01:00$/);
    expect(bookings[0].idempotency_key).toMatch(/^[0-9a-f-]{36}$/);

    // The draft is reset and never holds personal details.
    const draft = JSON.parse(sessionStorage.getItem("trimora.booking-draft.v1") ?? "{}");
    expect(draft).toMatchObject({ step: 1, serviceId: null, slot: null });
    expect(JSON.stringify(draft)).not.toContain("jan@example.com");
  });

  it("asks for valid details before continuing", async () => {
    installMockApi();
    const { user } = renderApp("/book");

    await chooseServiceBarberAndTime(user);
    await expectStep("Your details");
    await user.type(screen.getByLabelText("Email address"), "not-an-email");
    await user.click(screen.getByRole("button", { name: "Review booking" }));

    expect(await screen.findByText("Please enter your full name.")).toBeInTheDocument();
    expect(screen.getByText("Please enter a valid email address.")).toBeInTheDocument();
    expect(screen.getByText("Please accept the privacy notice and booking policy to continue.")).toBeInTheDocument();
    expect(screen.getByLabelText("Full name")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("heading", { level: 2, name: "Your details" })).toBeInTheDocument();
  });

  it("sends the customer back to pick another time when the slot was just taken", async () => {
    const { bookings, availabilityRequests } = installMockApi({
      onBook: () =>
        errorResponse(409, "slot_unavailable", "Sorry, this time slot is no longer available. Please choose another time."),
    });
    const { user } = renderApp("/book");

    await chooseServiceBarberAndTime(user);
    await fillDetails(user);
    await expectStep("Review & confirm");
    const lookupsBefore = availabilityRequests.length;

    await user.click(screen.getByRole("button", { name: "Confirm booking" }));

    await expectStep("Pick a date & time");
    expect(
      await screen.findByText("Sorry, this time slot is no longer available. Please choose another time."),
    ).toBeInTheDocument();
    // The old time is cleared and fresh availability is fetched.
    expect(screen.getByRole("button", { name: /Continue/ })).toBeDisabled();
    await waitFor(() => expect(availabilityRequests.length).toBeGreaterThan(lookupsBefore));
    expect(bookings).toHaveLength(1);
  });

  it("shows server-side field errors on the details step", async () => {
    installMockApi({
      onBook: () =>
        errorResponse(400, "validation_error", "Please correct the highlighted fields.", {
          customer_email: ["Enter a valid email address."],
        }),
    });
    const { user } = renderApp("/book");

    await chooseServiceBarberAndTime(user);
    await fillDetails(user);
    await expectStep("Review & confirm");
    await user.click(screen.getByRole("button", { name: "Confirm booking" }));

    await expectStep("Your details");
    expect(await screen.findByText("Enter a valid email address.")).toBeInTheDocument();
    // What the customer typed is kept.
    expect(screen.getByLabelText("Full name")).toHaveValue("Jan Peeters");
  });

  it("starts at the barber step with a preselected service from a Book Now link", async () => {
    installMockApi();
    const { user } = renderApp("/book?service=2");

    await expectStep("Choose your barber");
    // Only barbers offering the beard trim are offered.
    const options = await screen.findAllByRole("radio");
    expect(options.map((option) => option.closest("label")?.textContent)).toEqual([
      expect.stringContaining("Any available barber"),
      expect.stringContaining("Marco Ferreira"),
    ]);

    await user.click(screen.getByRole("radio", { name: /Marco Ferreira/ }));
    await user.click(screen.getByRole("button", { name: "Continue" }));
    await expectStep("Pick a date & time");
  });

  it("uses the barber's own availability when a barber is chosen", async () => {
    const { availabilityRequests } = installMockApi();
    const { user } = renderApp("/book");

    await chooseServiceBarberAndTime(user, { barber: /Liam De Smet/ });
    await expectStep("Your details");
    expect(availabilityRequests.at(-1)?.pathname).toBe("/api/v1/barbers/11/availability/");
  });
});

describe("confirmation page", () => {
  it("explains what to do when there is no recent booking", async () => {
    installMockApi();
    renderApp("/book/confirmation");
    expect(await screen.findByText("No recent booking found", {}, { timeout: 3000 })).toBeInTheDocument();
    const main = screen.getByRole("main");
    expect(within(main).getByRole("link", { name: "Book an appointment" })).toHaveAttribute("href", "/book");
  });
});
