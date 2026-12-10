import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, api } from "./api";

function mockFetch(response: Response | Error) {
  const fetchMock = vi.fn<typeof fetch>(() =>
    response instanceof Error ? Promise.reject(response) : Promise.resolve(response),
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("api client", () => {
  it("never sends cookies to the public API", async () => {
    const fetchMock = mockFetch(json([]));
    await api.services();
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/v1/services/");
    expect(init?.credentials).toBe("omit");
  });

  it("uses the shop-wide availability endpoint for any barber", async () => {
    const fetchMock = mockFetch(json({ slots: [] }));
    await api.availability({ service: 3, date: "2026-05-05", barber: null });
    expect(fetchMock.mock.calls[0][0]).toBe("/api/v1/availability/?service=3&date=2026-05-05");
  });

  it("uses the barber endpoint when a barber is chosen", async () => {
    const fetchMock = mockFetch(json({ slots: [] }));
    await api.availability({ service: 3, date: "2026-05-05", barber: 7 });
    expect(fetchMock.mock.calls[0][0]).toBe("/api/v1/barbers/7/availability/?service=3&date=2026-05-05");
  });

  it("posts bookings as JSON", async () => {
    const fetchMock = mockFetch(json({ reference: "TRM-ABCD2345" }, 201));
    await api.createAppointment({
      service: 1,
      barber: null,
      start: "2026-05-05T10:00:00+02:00",
      customer_name: "Jan",
      customer_email: "jan@example.com",
      customer_phone: "+32470123456",
      notes: "",
      accept_policy: true,
      idempotency_key: "4f6b7f39-3d55-4a47-9c3c-111111111111",
    });
    const [, init] = fetchMock.mock.calls[0];
    expect(init?.method).toBe("POST");
    expect(new Headers(init?.headers).get("Content-Type")).toBe("application/json");
    expect(JSON.parse(String(init?.body))).toMatchObject({ service: 1, accept_policy: true });
  });

  it("turns the backend error envelope into an ApiError", async () => {
    mockFetch(
      json(
        {
          error: {
            code: "slot_unavailable",
            message: "Sorry, this time slot is no longer available. Please choose another time.",
            fields: { start: ["Taken"] },
          },
        },
        409,
      ),
    );
    const error = await api.services().catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 409, code: "slot_unavailable", fields: { start: ["Taken"] } });
  });

  it("reports unreadable error responses generically", async () => {
    mockFetch(new Response("<html>Bad gateway</html>", { status: 502 }));
    await expect(api.services()).rejects.toMatchObject({ status: 502, code: "http_error" });
  });

  it("reports network failures with a friendly message", async () => {
    mockFetch(new TypeError("Failed to fetch"));
    await expect(api.services()).rejects.toMatchObject({ status: 0, code: "network_error" });
  });
});

/** A fetch mock that answers each call from `respond`, recording the calls. */
function routeFetch(respond: (path: string, init: RequestInit | undefined, call: number) => Response) {
  let calls = 0;
  const fetchMock = vi.fn<typeof fetch>((input, init) =>
    Promise.resolve(respond(new URL(String(input), "http://localhost").pathname, init, ++calls)),
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

const session = (token: string | null) => ({ customer: null, csrf_token: token });
const booking = {
  service: 1,
  barber: null,
  start: "2026-05-05T10:00:00+02:00",
  customer_name: "Jan",
  customer_email: "jan@example.com",
  customer_phone: "+32470123456",
  notes: "",
  accept_policy: true,
  idempotency_key: "4f6b7f39-3d55-4a47-9c3c-111111111111",
};

describe("api client with a customer login", () => {
  it("fetches a CSRF token before an account form and sends it with the login cookie", async () => {
    const fetchMock = routeFetch((path) =>
      path === "/api/v1/account/csrf/" ? json({ csrf_token: "first" }) : json(session("after-login")),
    );
    await api.login({ email: "jan@example.com", password: "secret" });

    const [[csrfUrl, csrfInit], [loginUrl, loginInit]] = fetchMock.mock.calls;
    expect(csrfUrl).toBe("/api/v1/account/csrf/");
    expect(csrfInit?.credentials).toBe("same-origin");
    expect(loginUrl).toBe("/api/v1/account/login/");
    expect(loginInit?.credentials).toBe("same-origin");
    expect(new Headers(loginInit?.headers).get("X-CSRFToken")).toBe("first");

    // The token that comes back with the new session is used from then on.
    await api.logout();
    expect(new Headers(fetchMock.mock.calls[2][1]?.headers).get("X-CSRFToken")).toBe("after-login");
  });

  it("retries once with a fresh token when the backend says it is stale", async () => {
    const fetchMock = routeFetch((path, _init, call) => {
      if (path === "/api/v1/account/csrf/") return json({ csrf_token: `fresh-${call}` });
      if (call === 2) return json({ error: { code: "csrf_failed", message: "Stale", fields: {} } }, 403);
      return json(session(null));
    });
    await api.logout();

    const urls = fetchMock.mock.calls.map(([url]) => url);
    expect(urls).toEqual([
      "/api/v1/account/csrf/",
      "/api/v1/account/logout/",
      "/api/v1/account/csrf/",
      "/api/v1/account/logout/",
    ]);
    expect(new Headers(fetchMock.mock.calls[3][1]?.headers).get("X-CSRFToken")).toBe("fresh-3");
  });

  it("does not retry other errors", async () => {
    const fetchMock = routeFetch((path) =>
      path === "/api/v1/account/csrf/"
        ? json({ csrf_token: "t" })
        : json({ error: { code: "invalid_credentials", message: "Nope", fields: {} } }, 400),
    );
    await expect(api.login({ email: "jan@example.com", password: "x" })).rejects.toMatchObject({
      code: "invalid_credentials",
    });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("sends a guest's booking with no token and no token request", async () => {
    const fetchMock = routeFetch(() => json({ reference: "TRM-ABCD2345" }, 201));
    await api.createAppointment(booking);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [, init] = fetchMock.mock.calls[0];
    // The cookie goes along so a logged-in customer's booking joins their account.
    expect(init?.credentials).toBe("same-origin");
    expect(new Headers(init?.headers).has("X-CSRFToken")).toBe(false);
  });

  it("uses the token from the session check when booking while logged in", async () => {
    const fetchMock = routeFetch((path) =>
      path === "/api/v1/account/session/" ? json(session("from-session")) : json({ reference: "TRM-ABCD2345" }, 201),
    );
    await api.session();
    await api.createAppointment(booking);
    expect(new Headers(fetchMock.mock.calls[1][1]?.headers).get("X-CSRFToken")).toBe("from-session");
  });
});
