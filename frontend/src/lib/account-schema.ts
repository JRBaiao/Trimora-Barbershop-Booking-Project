import { z } from "zod";

import { customerDetailsSchema } from "./booking-schema";

// Mirrors the backend (apps/accounts/serializers.py and Django's password
// validators) for instant feedback; the backend has the final say, e.g. on
// common passwords.
const emailField = (max: number) =>
  z
    .string()
    .trim()
    .min(1, { error: "Please enter your email address." })
    .max(max, { error: "This email address is too long." })
    .pipe(z.email({ error: "Please enter a valid email address." }));

const newPassword = z
  .string()
  .min(12, { error: "Use at least 12 characters." })
  .max(128, { error: "Use at most 128 characters." })
  .refine((value) => !/^\d+$/.test(value), { error: "Your password can't be only numbers." });

export const loginSchema = z.object({
  email: emailField(254),
  password: z.string().min(1, { error: "Please enter your password." }),
});

export const registerSchema = z.object({
  name: customerDetailsSchema.shape.customer_name,
  // The email is also the account's username, which is limited to 150 characters.
  email: emailField(150),
  phone: customerDetailsSchema.shape.customer_phone,
  password: newPassword,
  accept_privacy: z.boolean().refine((value) => value, {
    error: "Please accept the privacy notice to create an account.",
  }),
});

/** Editing one's details. The current password is checked by the page only when the email changes. */
export const profileSchema = z.object({
  name: registerSchema.shape.name,
  email: emailField(150),
  phone: registerSchema.shape.phone,
  current_password: z.string(),
});

export const changePasswordSchema = z
  .object({
    current_password: z.string().min(1, { error: "Please enter your current password." }),
    new_password: newPassword,
  })
  .refine((values) => values.new_password !== values.current_password, {
    error: "Choose a password different from your current one.",
    path: ["new_password"],
  });

export const deleteAccountSchema = z.object({
  password: z.string().min(1, { error: "Please enter your password." }),
});

export const forgotPasswordSchema = z.object({ email: emailField(254) });

export const resetPasswordSchema = z.object({ password: newPassword });

export type LoginInput = z.input<typeof loginSchema>;
export type LoginValues = z.output<typeof loginSchema>;
export type RegisterInput = z.input<typeof registerSchema>;
export type RegisterValues = z.output<typeof registerSchema>;
export type ProfileInput = z.input<typeof profileSchema>;
export type ProfileValues = z.output<typeof profileSchema>;
export type ChangePasswordInput = z.input<typeof changePasswordSchema>;
export type DeleteAccountInput = z.input<typeof deleteAccountSchema>;
export type ForgotPasswordInput = z.input<typeof forgotPasswordSchema>;
export type ForgotPasswordValues = z.output<typeof forgotPasswordSchema>;
export type ResetPasswordInput = z.input<typeof resetPasswordSchema>;
export type ResetPasswordValues = z.output<typeof resetPasswordSchema>;

/**
 * Where to go after logging in: a path on this site from `?next=`, never
 * another website (so the link can't be used to send people elsewhere).
 */
export function safeNextPath(next: string | null, fallback = "/account"): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\")) return fallback;
  return next;
}
