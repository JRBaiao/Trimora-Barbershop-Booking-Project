import { zodResolver } from "@hookform/resolvers/zod";
import { type Ref, useEffect } from "react";
import { Controller, useForm } from "react-hook-form";
import { Link } from "react-router";

import { Field } from "@/components/forms/Field";
import { fieldA11y } from "@/components/forms/field-a11y";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { type CustomerDetails, type CustomerDetailsInput, customerDetailsSchema } from "@/lib/booking-schema";
import type { Customer } from "@/lib/types";

import { StepHeading } from "./StepHeading";
import { StepNav } from "./StepNav";

type FieldName = keyof CustomerDetailsInput;

interface StepDetailsProps {
  defaultValues: CustomerDetailsInput;
  serverErrors?: Record<string, string[]>;
  onSubmit: (details: CustomerDetails) => void;
  onBack: () => void;
  headingRef?: Ref<HTMLHeadingElement>;
  /** The logged-in customer, whose saved details fill the form. */
  customer?: Customer | null;
}

export function StepDetails({ defaultValues, serverErrors, onSubmit, onBack, headingRef, customer }: StepDetailsProps) {
  const {
    register,
    control,
    handleSubmit,
    setError,
    watch,
    formState: { errors },
  } = useForm<CustomerDetailsInput, unknown, CustomerDetails>({
    resolver: zodResolver(customerDetailsSchema),
    defaultValues,
    mode: "onTouched",
  });

  useEffect(() => {
    for (const [field, messages] of Object.entries(serverErrors ?? {})) {
      if (field in defaultValues && messages[0]) {
        setError(field as FieldName, { type: "server", message: messages[0] }, { shouldFocus: true });
      }
    }
  }, [serverErrors, setError, defaultValues]);

  const notesLength = watch("notes")?.length ?? 0;
  const a11y = (name: FieldName) => fieldA11y(name, errors[name]);

  return (
    <section>
      <StepHeading ref={headingRef} step={4} title="Your details">
        {customer ? (
          <>
            Logged in as <span className="text-white">{customer.email}</span>. We've filled in your saved details:
            change anything that's different for this visit.
          </>
        ) : (
          <>
            No account needed. We only use these details to manage your appointment. Have an account?{" "}
            <Link to="/account/login?next=/book" className="text-gold underline underline-offset-4">
              Log in
            </Link>{" "}
            to fill them in automatically.
          </>
        )}
      </StepHeading>

      <form noValidate onSubmit={handleSubmit(onSubmit)} className="relative space-y-6">
        <Field id="customer_name" label="Full name" error={errors.customer_name?.message}>
          <Input id="customer_name" autoComplete="name" {...register("customer_name")} {...a11y("customer_name")} />
        </Field>

        <div className="grid gap-6 sm:grid-cols-2">
          <Field
            id="customer_email"
            label="Email address"
            hint="For your confirmation"
            error={errors.customer_email?.message}
          >
            <Input
              id="customer_email"
              type="email"
              inputMode="email"
              autoComplete="email"
              {...register("customer_email")}
              {...a11y("customer_email")}
            />
          </Field>
          <Field id="customer_phone" label="Phone number" hint="In case we need to reach you" error={errors.customer_phone?.message}>
            <Input
              id="customer_phone"
              type="tel"
              inputMode="tel"
              autoComplete="tel"
              placeholder="+32 470 12 34 56"
              {...register("customer_phone")}
              {...a11y("customer_phone")}
            />
          </Field>
        </div>

        <Field id="notes" label="Notes for your barber" hint={`Optional · ${notesLength}/500`} error={errors.notes?.message}>
          <Textarea
            id="notes"
            rows={3}
            maxLength={500}
            placeholder="Anything we should know? e.g. “Keep the length on top”"
            {...register("notes")}
            {...a11y("notes")}
          />
        </Field>

        {/* Honeypot: invisible to people and assistive technology. */}
        <div aria-hidden="true" className="absolute -left-[10000px] h-px w-px overflow-hidden">
          <label htmlFor="website">Leave this field empty</label>
          <input id="website" type="text" tabIndex={-1} autoComplete="off" {...register("website")} />
        </div>

        <div className="space-y-2">
          <div className="flex items-start gap-3 rounded-md border border-white/10 bg-ink-soft p-5">
            <Controller
              control={control}
              name="accept_policy"
              render={({ field }) => (
                <Checkbox
                  id="accept_policy"
                  ref={field.ref}
                  checked={field.value}
                  onCheckedChange={(value) => field.onChange(value === true)}
                  onBlur={field.onBlur}
                  className="mt-0.5"
                  {...a11y("accept_policy")}
                />
              )}
            />
            <Label htmlFor="accept_policy" className="text-sm leading-relaxed font-normal text-silver">
              I have read the{" "}
              <Link to="/privacy" target="_blank" rel="noopener" className="text-gold underline underline-offset-4">
                privacy notice
              </Link>{" "}
              and accept the{" "}
              <Link to="/booking-policy" target="_blank" rel="noopener" className="text-gold underline underline-offset-4">
                booking &amp; cancellation policy
              </Link>
              .
            </Label>
          </div>
          {errors.accept_policy && (
            <p id="accept_policy-error" className="text-sm text-destructive">
              {errors.accept_policy.message}
            </p>
          )}
        </div>

        <StepNav onBack={onBack} nextType="submit" nextLabel="Review booking" />
      </form>
    </section>
  );
}
