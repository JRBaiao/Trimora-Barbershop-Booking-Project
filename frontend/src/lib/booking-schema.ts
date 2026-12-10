import { z } from "zod";

// Mirrors the backend validators (apps/core/validators.py) so customers get
// instant feedback; the backend remains the source of truth.
const PHONE_PATTERN = /^\+?[0-9\s().\-/]{6,24}$/;
const FORBIDDEN_NAME_CHARS = /[<>{}[\]\\/@#$%^*=|~`]/;

export const customerDetailsSchema = z.object({
  customer_name: z
    .string()
    .trim()
    .min(2, { error: "Please enter your full name." })
    .max(120, { error: "Please use at most 120 characters." })
    .refine((value) => !FORBIDDEN_NAME_CHARS.test(value), {
      error: "Names may only contain letters, spaces, apostrophes and hyphens.",
    }),
  customer_email: z
    .string()
    .trim()
    .min(1, { error: "Please enter your email address." })
    .max(254, { error: "This email address is too long." })
    .pipe(z.email({ error: "Please enter a valid email address." })),
  customer_phone: z
    .string()
    .trim()
    .min(1, { error: "Please enter your phone number." })
    .refine(
      (value) => {
        const digits = value.replace(/\D/g, "").length;
        return PHONE_PATTERN.test(value) && digits >= 6 && digits <= 15;
      },
      { error: "Please enter a valid phone number, e.g. +32 470 12 34 56." },
    ),
  notes: z.string().max(500, { error: "Notes can be at most 500 characters." }),
  accept_policy: z.boolean().refine((value) => value, {
    error: "Please accept the privacy notice and booking policy to continue.",
  }),
  /** Honeypot: hidden from people, tempting for bots. */
  website: z.string().optional(),
});

export type CustomerDetailsInput = z.input<typeof customerDetailsSchema>;
export type CustomerDetails = z.output<typeof customerDetailsSchema>;

export const emptyCustomerDetails: CustomerDetailsInput = {
  customer_name: "",
  customer_email: "",
  customer_phone: "",
  notes: "",
  accept_policy: false,
  website: "",
};
