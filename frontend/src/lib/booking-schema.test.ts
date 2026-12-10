import { describe, expect, it } from "vitest";

import { customerDetailsSchema, emptyCustomerDetails } from "./booking-schema";

const valid = {
  ...emptyCustomerDetails,
  customer_name: "Jan Peeters",
  customer_email: "jan@example.com",
  customer_phone: "+32 470 12 34 56",
  accept_policy: true,
};

function errorsFor(input: Record<string, unknown>) {
  const result = customerDetailsSchema.safeParse(input);
  if (result.success) return {} as Record<string, string>;
  // Keep the first message per field, as the form resolver does.
  const errors: Record<string, string> = {};
  for (const issue of result.error.issues) errors[issue.path.join(".")] ??= issue.message;
  return errors;
}

describe("customerDetailsSchema", () => {
  it("accepts valid details and trims whitespace", () => {
    const result = customerDetailsSchema.parse({ ...valid, customer_name: "  Jan Peeters ", customer_email: " jan@example.com " });
    expect(result.customer_name).toBe("Jan Peeters");
    expect(result.customer_email).toBe("jan@example.com");
  });

  it("accepts names with accents, apostrophes and hyphens", () => {
    expect(errorsFor({ ...valid, customer_name: "Zoë O'Brien-Dupré" })).toEqual({});
  });

  it("requires every mandatory field", () => {
    const errors = errorsFor(emptyCustomerDetails);
    expect(errors.customer_name).toBe("Please enter your full name.");
    expect(errors.customer_email).toBe("Please enter your email address.");
    expect(errors.customer_phone).toBe("Please enter your phone number.");
    expect(errors.accept_policy).toBe("Please accept the privacy notice and booking policy to continue.");
    expect(errors.notes).toBeUndefined();
  });

  it("rejects markup and symbols in names", () => {
    expect(errorsFor({ ...valid, customer_name: "<script>alert(1)</script>" }).customer_name).toMatch(/only contain/);
    expect(errorsFor({ ...valid, customer_name: "jan@example.com" }).customer_name).toMatch(/only contain/);
  });

  it("rejects invalid email addresses", () => {
    expect(errorsFor({ ...valid, customer_email: "not-an-email" }).customer_email).toBe(
      "Please enter a valid email address.",
    );
  });

  it.each(["12345", "call me", "+32 470 12 34 56 78 90 12", "++32470123456"])("rejects phone %j", (phone) => {
    expect(errorsFor({ ...valid, customer_phone: phone }).customer_phone).toMatch(/valid phone number/);
  });

  it.each(["+32 470 12 34 56", "0470/12.34.56", "(02) 123-45-67"])("accepts phone %j", (phone) => {
    expect(errorsFor({ ...valid, customer_phone: phone })).toEqual({});
  });

  it("limits notes to 500 characters", () => {
    expect(errorsFor({ ...valid, notes: "x".repeat(500) })).toEqual({});
    expect(errorsFor({ ...valid, notes: "x".repeat(501) }).notes).toMatch(/500/);
  });
});
