import { screen, waitFor, within } from "@testing-library/react";
import type { UserEvent } from "@testing-library/user-event";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";

import { customerPassword, goodResetToken, installMockApi } from "@/test/mock-api";
import { preloadPages, renderApp } from "@/test/render";

beforeAll(preloadPages, 30_000);

afterEach(() => {
  vi.unstubAllGlobals();
});

type FetchMock = ReturnType<typeof installMockApi>["fetchMock"];

/** The fetch calls made to one API path, with their request options. */
function callsTo(fetchMock: FetchMock, path: string) {
  return fetchMock.mock.calls
    .filter(([input]) => new URL(String(input), "http://localhost").pathname === path)
    .map(([, init]) => ({
      init,
      headers: new Headers(init?.headers),
      body: init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : undefined,
    }));
}

const mainNav = () => within(screen.getByRole("navigation", { name: "Main" }));

async function heading(name: string | RegExp) {
  return screen.findByRole("heading", { level: 1, name }, { timeout: 3000 });
}

async function logIn(user: UserEvent, password = customerPassword) {
  await heading("Welcome back");
  await user.type(screen.getByLabelText("Email address"), "jan@example.com");
  await user.type(screen.getByLabelText("Password"), password);
  await user.click(screen.getByRole("button", { name: "Log in" }));
}

async function bookUpToDetails(user: UserEvent) {
  const step = (title: string) => screen.findByRole("heading", { level: 2, name: title }, { timeout: 3000 });
  await step("Choose your service");
  await user.click(await screen.findByRole("radio", { name: /Classic Haircut/ }));
  await user.click(screen.getByRole("button", { name: "Continue" }));
  await step("Choose your barber");
  await user.click(await screen.findByRole("radio", { name: /Any available barber/ }));
  await user.click(screen.getByRole("button", { name: "Continue" }));
  await step("Pick a date & time");
  await user.click(screen.getByRole("button", { name: /^Today,/ }));
  await user.click(await screen.findByRole("radio", { name: "10:00" }));
  await user.click(screen.getByRole("button", { name: "Continue" }));
  return within((await step("Your details")).closest("section")!);
}

describe("customer accounts", () => {
  it("logs in from the navbar, shows the customer's appointments and logs out", async () => {
    const { fetchMock } = installMockApi();
    const { user } = renderApp("/");

    await user.click(await mainNav().findByRole("link", { name: "Log in" }));
    await logIn(user);

    expect(await heading("Hello, Jan.")).toBeInTheDocument();
    expect(await screen.findByText("TRM-UPC0M1NG")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Past and cancelled" })).toBeInTheDocument();
    expect(screen.getByText("Completed")).toBeInTheDocument();
    expect(screen.getByText("jan@example.com")).toBeInTheDocument();
    expect(mainNav().getByRole("link", { name: "My account" })).toHaveAttribute("href", "/account");

    // The form fetched a CSRF token first, then sent it with the login cookie.
    const [csrf] = callsTo(fetchMock, "/api/v1/account/csrf/");
    expect(csrf.init?.credentials).toBe("same-origin");
    const [login] = callsTo(fetchMock, "/api/v1/account/login/");
    expect(login.init?.credentials).toBe("same-origin");
    expect(login.headers.get("X-CSRFToken")).toMatch(/^token-\d+$/);
    expect(login.body).toEqual({ email: "jan@example.com", password: customerPassword });

    await user.click(screen.getByRole("button", { name: "Log out" }));
    expect(await screen.findByText("You're logged out. See you next time.")).toBeInTheDocument();
    expect(await mainNav().findByRole("link", { name: "Log in" })).toBeInTheDocument();
    expect(callsTo(fetchMock, "/api/v1/account/logout/")).toHaveLength(1);
  });

  it("explains a wrong password without saying which part was wrong", async () => {
    installMockApi();
    const { user } = renderApp("/account/login");
    await logIn(user, "not-my-password");
    expect(await screen.findByText("The email address or password is incorrect.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: "Welcome back" })).toBeInTheDocument();
  });

  it("asks guests to log in before showing the account page, then takes them there", async () => {
    installMockApi();
    const { user } = renderApp("/account");
    await logIn(user);
    expect(await heading("Hello, Jan.")).toBeInTheDocument();
  });

  it("creates an account", async () => {
    const { fetchMock } = installMockApi();
    const { user } = renderApp("/account/register");

    await heading("Create your account");
    await user.type(screen.getByLabelText("Full name"), "Ana Silva");
    await user.type(screen.getByLabelText("Email address"), "Ana@Example.com");
    await user.type(screen.getByLabelText("Phone number"), "+32 470 99 88 77");
    await user.type(screen.getByLabelText("Password"), "too-short");
    await user.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByText("Use at least 12 characters.")).toBeInTheDocument();
    expect(screen.getByText("Please accept the privacy notice to create an account.")).toBeInTheDocument();
    expect(callsTo(fetchMock, "/api/v1/account/register/")).toHaveLength(0);

    await user.clear(screen.getByLabelText("Password"));
    await user.type(screen.getByLabelText("Password"), "a-much-longer-passw0rd");
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: "Create account" }));

    expect(await heading("Hello, Ana.")).toBeInTheDocument();
    expect(callsTo(fetchMock, "/api/v1/account/register/")[0].body).toEqual({
      name: "Ana Silva",
      email: "Ana@Example.com",
      phone: "+32 470 99 88 77",
      password: "a-much-longer-passw0rd",
      accept_privacy: true,
    });
  });

  it("shows the backend's message when the email already has an account", async () => {
    installMockApi();
    const { user } = renderApp("/account/register");
    await heading("Create your account");
    await user.type(screen.getByLabelText("Full name"), "Jan Peeters");
    await user.type(screen.getByLabelText("Email address"), "jan@example.com");
    await user.type(screen.getByLabelText("Phone number"), "+32 470 12 34 56");
    await user.type(screen.getByLabelText("Password"), "a-much-longer-passw0rd");
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByText(/An account with this email address already exists/)).toBeInTheDocument();
    expect(screen.getByLabelText("Email address")).toHaveAttribute("aria-invalid", "true");
  });
});

describe("booking with an account", () => {
  it("fills in the details of a logged-in customer and books into their account", async () => {
    const { fetchMock, bookings } = installMockApi({ loggedIn: true });
    const { user } = renderApp("/book");

    const details = await bookUpToDetails(user);
    expect(details.getByText("jan@example.com")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByLabelText("Full name")).toHaveValue("Jan Peeters"));
    expect(screen.getByLabelText("Email address")).toHaveValue("jan@example.com");
    expect(screen.getByLabelText("Phone number")).toHaveValue("+32 470 12 34 56");

    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: "Review booking" }));
    await screen.findByRole("heading", { level: 2, name: "Review & confirm" });
    await user.click(screen.getByRole("button", { name: "Confirm booking" }));

    expect(await heading(/You're booked in, Jan/)).toBeInTheDocument();
    expect(bookings[0]).toMatchObject({ customer_name: "Jan Peeters", customer_email: "jan@example.com" });
    // The login cookie and CSRF token go with the booking, so it joins the account.
    const [booking] = callsTo(fetchMock, "/api/v1/appointments/");
    expect(booking.init?.credentials).toBe("same-origin");
    expect(booking.headers.get("X-CSRFToken")).toMatch(/^token-\d+$/);
    expect(screen.getByRole("link", { name: "See all my appointments" })).toHaveAttribute("href", "/account");
  });

  it("offers guests a log-in that brings them back to their booking", async () => {
    const { fetchMock } = installMockApi();
    const { user } = renderApp("/book");

    const details = await bookUpToDetails(user);
    expect(screen.getByLabelText("Full name")).toHaveValue("");
    await user.click(details.getByRole("link", { name: "Log in" }));
    await logIn(user);

    // Back on the details step, with the selections kept and the details filled in.
    await screen.findByRole("heading", { level: 2, name: "Your details" }, { timeout: 3000 });
    await waitFor(() => expect(screen.getByLabelText("Full name")).toHaveValue("Jan Peeters"));
    // A guest booking needs no token, so none was fetched until the log-in form.
    expect(callsTo(fetchMock, "/api/v1/account/csrf/")).toHaveLength(1);
  });
});

describe("account settings", () => {
  it("edits the customer's name and phone", async () => {
    const { fetchMock } = installMockApi({ loggedIn: true });
    const { user } = renderApp("/account");

    await heading("Hello, Jan.");
    await user.click(screen.getByRole("link", { name: "Edit details" }));
    await heading("Account settings");
    expect(screen.getByLabelText("Full name")).toHaveValue("Jan Peeters");
    // The password is only needed to change the email address.
    expect(screen.queryByLabelText("Current password")).not.toBeInTheDocument();

    await user.clear(screen.getByLabelText("Full name"));
    await user.type(screen.getByLabelText("Full name"), "Jan Peeters-Smit");
    await user.clear(screen.getByLabelText("Phone number"));
    await user.type(screen.getByLabelText("Phone number"), "+32 470 00 11 22");
    await user.click(screen.getByRole("button", { name: "Save changes" }));

    expect(await screen.findByText("Your details are saved.")).toBeInTheDocument();
    expect(await heading("Hello, Jan.")).toBeInTheDocument();
    expect(screen.getByText("Jan Peeters-Smit")).toBeInTheDocument();
    expect(screen.getByText("+32 470 00 11 22")).toBeInTheDocument();

    const [save] = callsTo(fetchMock, "/api/v1/account/profile/");
    expect(save.init?.method).toBe("PUT");
    expect(save.headers.get("X-CSRFToken")).toMatch(/^token-\d+$/);
    expect(save.body).toEqual({ name: "Jan Peeters-Smit", email: "jan@example.com", phone: "+32 470 00 11 22" });
  });

  it("asks for the current password to change the email address", async () => {
    const { fetchMock } = installMockApi({ loggedIn: true });
    const { user } = renderApp("/account/settings");

    await heading("Account settings");
    await user.clear(screen.getByLabelText("Email address"));
    await user.type(screen.getByLabelText("Email address"), "jan.new@example.com");
    const save = () => user.click(screen.getByRole("button", { name: "Save changes" }));

    await save();
    expect(await screen.findByText("Enter your current password to change your email address.")).toBeInTheDocument();
    expect(callsTo(fetchMock, "/api/v1/account/profile/")).toHaveLength(0);

    await user.type(screen.getByLabelText("Current password"), "not-my-password");
    await save();
    expect(await screen.findByText("Your password is incorrect.")).toBeInTheDocument();
    expect(screen.getByLabelText("Current password")).toHaveAttribute("aria-invalid", "true");

    await user.clear(screen.getByLabelText("Current password"));
    await user.type(screen.getByLabelText("Current password"), customerPassword);
    await save();
    expect(await heading("Hello, Jan.")).toBeInTheDocument();
    expect(screen.getByText("jan.new@example.com")).toBeInTheDocument();
    expect(callsTo(fetchMock, "/api/v1/account/profile/").at(-1)?.body).toMatchObject({
      email: "jan.new@example.com",
      current_password: customerPassword,
    });
  });

  it("changes the password after checking the current one", async () => {
    const { fetchMock } = installMockApi({ loggedIn: true });
    const { user } = renderApp("/account");
    await heading("Hello, Jan.");

    // The account page's link opens the form; Cancel closes it.
    await user.click(screen.getByRole("link", { name: "Change password" }));
    await heading("Account settings");
    expect(screen.getByLabelText("Current password")).toHaveFocus();
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.queryByLabelText("New password")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Change password" })).toHaveFocus();

    await user.click(screen.getByRole("button", { name: "Change password" }));
    const currentField = screen.getByLabelText("Current password");
    const newField = screen.getByLabelText("New password");
    const save = () => user.click(screen.getByRole("button", { name: "Save new password" }));
    expect(currentField).toHaveFocus();
    expect(screen.getByRole("link", { name: "Forgot password?" })).toHaveAttribute("href", "/account/forgot-password");

    // Checked in the browser first: no request for these.
    await user.type(currentField, customerPassword);
    await user.type(newField, "short");
    await save();
    expect(await screen.findByText("Use at least 12 characters.")).toBeInTheDocument();
    await user.clear(newField);
    await user.type(newField, customerPassword);
    await save();
    expect(await screen.findByText("Choose a password different from your current one.")).toBeInTheDocument();
    expect(callsTo(fetchMock, "/api/v1/account/password/")).toHaveLength(0);

    // The server's verdicts land on the right field.
    await user.clear(newField);
    await user.type(newField, "password1234");
    await save();
    expect(await screen.findByText("This password is too common.")).toBeInTheDocument();
    expect(newField).toHaveAttribute("aria-invalid", "true");

    await user.clear(currentField);
    await user.type(currentField, "not-my-password");
    await user.clear(newField);
    await user.type(newField, "a-brand-New-passw0rd");
    await save();
    expect(await screen.findByText("Your password is incorrect.")).toBeInTheDocument();
    expect(currentField).toHaveAttribute("aria-invalid", "true");

    await user.clear(currentField);
    await user.type(currentField, customerPassword);
    await save();
    expect(await screen.findByText("Your password has been changed.")).toBeInTheDocument();
    expect(screen.queryByLabelText("New password")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Change password" })).toHaveFocus();
    // Still logged in on this page.
    expect(mainNav().getByRole("link", { name: "My account" })).toBeInTheDocument();

    const calls = callsTo(fetchMock, "/api/v1/account/password/");
    expect(calls.at(-1)?.body).toEqual({ current_password: customerPassword, new_password: "a-brand-New-passw0rd" });
    expect(calls.at(-1)?.headers.get("X-CSRFToken")).toMatch(/^token-\d+$/);
  });

  it("deletes the account once the customer confirms with their password", async () => {
    const { fetchMock } = installMockApi({ loggedIn: true });
    const { user } = renderApp("/account");

    await heading("Hello, Jan.");
    await user.click(screen.getByRole("link", { name: "Delete account" }));
    await heading("Account settings");
    // It says plainly what happens to the booking that's still coming up.
    expect(
      await screen.findByText("Your upcoming appointment stays booked: deleting your account doesn't cancel it."),
    ).toBeInTheDocument();

    // Changing one's mind is one click.
    await user.click(screen.getByRole("button", { name: "Delete account" }));
    await user.click(screen.getByRole("button", { name: "Keep my account" }));
    expect(screen.queryByLabelText("Your password")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Delete account" }));
    expect(screen.getByLabelText("Your password")).toHaveFocus();
    await user.type(screen.getByLabelText("Your password"), "not-my-password");
    await user.click(screen.getByRole("button", { name: "Delete my account permanently" }));
    expect(await screen.findByText("Your password is incorrect.")).toBeInTheDocument();

    await user.clear(screen.getByLabelText("Your password"));
    await user.type(screen.getByLabelText("Your password"), customerPassword);
    await user.click(screen.getByRole("button", { name: "Delete my account permanently" }));

    expect(await screen.findByText("Your account has been deleted.")).toBeInTheDocument();
    await waitFor(() => expect(document.getElementById("hero-title")).toBeInTheDocument());
    expect(mainNav().getByRole("link", { name: "Log in" })).toBeInTheDocument();
    expect(callsTo(fetchMock, "/api/v1/account/delete/").map((call) => call.body)).toEqual([
      { password: "not-my-password" },
      { password: customerPassword },
    ]);
  });

  it("asks guests to log in first", async () => {
    installMockApi();
    const { user } = renderApp("/account/settings");
    await logIn(user);
    expect(await heading("Account settings")).toBeInTheDocument();
  });
});

describe("password reset", () => {
  it("confirms a reset request without revealing whether the account exists", async () => {
    const { fetchMock } = installMockApi();
    const { user } = renderApp("/account/login");
    await heading("Welcome back");
    await user.click(screen.getByRole("link", { name: "Forgot password?" }));

    await heading("Forgot your password?");
    await user.type(screen.getByLabelText("Email address"), "someone@example.com");
    await user.click(screen.getByRole("button", { name: "Send reset link" }));
    expect(await screen.findByText("Check your inbox")).toBeInTheDocument();
    expect(callsTo(fetchMock, "/api/v1/account/password-reset/")[0].body).toEqual({ email: "someone@example.com" });
  });

  it("sets a new password from the emailed link and logs the customer in", async () => {
    const { fetchMock } = installMockApi();
    const { user } = renderApp(`/account/reset-password#uid=MQ&token=${goodResetToken}`);

    await heading("Choose a new password");
    await user.type(screen.getByLabelText("New password"), "a-brand-new-passw0rd");
    await user.click(screen.getByRole("button", { name: "Save new password" }));

    expect(await heading("Hello, Jan.")).toBeInTheDocument();
    expect(callsTo(fetchMock, "/api/v1/account/password-reset/confirm/")[0].body).toEqual({
      uid: "MQ",
      token: goodResetToken,
      password: "a-brand-new-passw0rd",
    });
  });

  it("offers a new link when the old one has expired or is incomplete", async () => {
    installMockApi();
    const { user } = renderApp("/account/reset-password#uid=MQ&token=expired");
    await heading("Choose a new password");
    await user.type(screen.getByLabelText("New password"), "a-brand-new-passw0rd");
    await user.click(screen.getByRole("button", { name: "Save new password" }));
    expect(await screen.findByText(/invalid or has expired/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Send me a new link" })).toHaveAttribute("href", "/account/forgot-password");
  });

  it("explains an incomplete link", async () => {
    installMockApi();
    renderApp("/account/reset-password");
    expect(await screen.findByText(/This link is incomplete/)).toBeInTheDocument();
  });
});

describe("staff login", () => {
  it("is linked discreetly from the footer and the log-in page", async () => {
    installMockApi();
    renderApp("/account/login");
    await heading("Welcome back");
    expect(screen.getByRole("link", { name: "Staff login" })).toHaveAttribute("href", "/admin/");
    expect(screen.getByRole("link", { name: "Use the staff login" })).toHaveAttribute("href", "/admin/");
  });
});
