import { describe, expect, it } from "vitest";

import { changePasswordSchema, registerSchema, safeNextPath } from "./account-schema";

describe("safeNextPath", () => {
  it("keeps paths on this site", () => {
    expect(safeNextPath("/book")).toBe("/book");
    expect(safeNextPath("/account?tab=past")).toBe("/account?tab=past");
  });

  it.each([null, "", "https://evil.example", "//evil.example", "/\\evil.example", "javascript:alert(1)"])(
    "never leaves the site for %s",
    (next) => {
      expect(safeNextPath(next)).toBe("/account");
    },
  );
});

describe("registerSchema", () => {
  const valid = {
    name: "Ana Silva",
    email: "ana@example.com",
    phone: "+32 470 99 88 77",
    password: "a-much-longer-passw0rd",
    accept_privacy: true,
  };

  it("accepts a complete sign-up", () => {
    expect(registerSchema.safeParse(valid).success).toBe(true);
  });

  it.each([
    ["password", "short"],
    ["password", "123456789012345"],
    ["accept_privacy", false],
    ["email", `${"a".repeat(140)}@example.com`],
  ])("rejects %s = %s", (field, value) => {
    const result = registerSchema.safeParse({ ...valid, [field]: value });
    expect(result.success).toBe(false);
    expect(result.error?.issues[0]?.path).toEqual([field]);
  });
});

describe("changePasswordSchema", () => {
  const errorsFor = (current_password: string, new_password: string) => {
    const result = changePasswordSchema.safeParse({ current_password, new_password });
    const errors: Record<string, string[]> = {};
    for (const issue of result.error?.issues ?? []) (errors[issue.path.join(".")] ??= []).push(issue.message);
    return errors;
  };

  it("accepts a new password that follows the rules", () => {
    expect(errorsFor("old-Strong-passw0rd", "a-brand-New-passw0rd")).toEqual({});
  });

  it("needs the current password and a different, long enough new one", () => {
    expect(errorsFor("", "a-brand-New-passw0rd").current_password).toEqual(["Please enter your current password."]);
    expect(errorsFor("old-Strong-passw0rd", "short").new_password).toEqual(["Use at least 12 characters."]);
    expect(errorsFor("old-Strong-passw0rd", "123456789012345").new_password).toEqual([
      "Your password can't be only numbers.",
    ]);
    expect(errorsFor("old-Strong-passw0rd", "old-Strong-passw0rd").new_password).toEqual([
      "Choose a password different from your current one.",
    ]);
  });
});
