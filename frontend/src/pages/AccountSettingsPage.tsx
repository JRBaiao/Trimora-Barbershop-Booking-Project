import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowLeft } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { Link, Navigate, useLocation, useNavigate } from "react-router";
import { toast } from "sonner";

import { Spinner } from "@/components/common/States";
import { Field } from "@/components/forms/Field";
import { fieldA11y } from "@/components/forms/field-a11y";
import { FormAlert } from "@/components/forms/FormAlert";
import { PasswordInput } from "@/components/forms/PasswordInput";
import { SubmitButton } from "@/components/forms/SubmitButton";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  type ChangePasswordInput,
  type DeleteAccountInput,
  type ProfileInput,
  type ProfileValues,
  changePasswordSchema,
  deleteAccountSchema,
  profileSchema,
} from "@/lib/account-schema";
import { showServerError } from "@/lib/form-errors";
import { usePageTitle } from "@/lib/hooks";
import {
  useBusinessSettings,
  useChangePassword,
  useDeleteAccount,
  useMyAppointments,
  useSession,
  useUpdateProfile,
} from "@/lib/queries";
import type { Customer } from "@/lib/types";

const PASSWORD_SECTION_ID = "password";
const DELETE_SECTION_ID = "delete-account";

function DetailsForm({ customer }: { customer: Customer }) {
  const navigate = useNavigate();
  const update = useUpdateProfile();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    watch,
    formState: { errors },
  } = useForm<ProfileInput, unknown, ProfileValues>({
    resolver: zodResolver(profileSchema),
    defaultValues: { name: customer.name, email: customer.email, phone: customer.phone, current_password: "" },
    mode: "onTouched",
  });
  const changesEmail = (email: string) => email.trim().toLowerCase() !== customer.email;
  const emailChanged = changesEmail(watch("email") ?? "");

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    const withNewEmail = changesEmail(values.email);
    if (withNewEmail && !values.current_password) {
      setError(
        "current_password",
        { type: "required", message: "Enter your current password to change your email address." },
        { shouldFocus: true },
      );
      return;
    }
    try {
      await update.mutateAsync({
        name: values.name,
        email: values.email,
        phone: values.phone,
        ...(withNewEmail ? { current_password: values.current_password } : {}),
      });
      toast.success("Your details are saved.");
      navigate("/account");
    } catch (error) {
      setFormError(showServerError(error, setError, ["name", "email", "phone", "current_password"]));
    }
  });

  return (
    <section aria-labelledby="details-title" className="border border-white/10 bg-ink-soft p-6 sm:p-10">
      <h2 id="details-title" className="font-display text-3xl text-white">
        Your details
      </h2>
      <p className="mt-2 text-sm text-silver">These fill in the booking form for you.</p>

      <form noValidate onSubmit={onSubmit} className="mt-8 space-y-6">
        {formError && <FormAlert>{formError}</FormAlert>}
        <Field id="name" label="Full name" error={errors.name?.message}>
          <Input id="name" autoComplete="name" {...register("name")} {...fieldA11y("name", errors.name)} />
        </Field>
        <Field id="email" label="Email address" hint="Also what you log in with" error={errors.email?.message}>
          <Input
            id="email"
            type="email"
            inputMode="email"
            autoComplete="email"
            {...register("email")}
            {...fieldA11y("email", errors.email)}
          />
        </Field>
        {emailChanged && (
          <Field
            id="current_password"
            label="Current password"
            hint="Needed to change your email address"
            error={errors.current_password?.message}
          >
            <PasswordInput
              id="current_password"
              autoComplete="current-password"
              {...register("current_password")}
              {...fieldA11y("current_password", errors.current_password)}
            />
          </Field>
        )}
        <Field id="phone" label="Phone number" hint="In case we need to reach you" error={errors.phone?.message}>
          <Input
            id="phone"
            type="tel"
            inputMode="tel"
            autoComplete="tel"
            placeholder="+32 470 12 34 56"
            {...register("phone")}
            {...fieldA11y("phone", errors.phone)}
          />
        </Field>
        <p className="text-sm text-silver">
          Appointments you've already booked keep the details you gave at the time. To change one, call us.
        </p>
        <div className="flex flex-wrap items-center gap-4">
          <SubmitButton pending={update.isPending} label="Save changes" pendingLabel="Saving…" className="sm:w-auto" />
          <Button asChild variant="ghost" size="lg">
            <Link to="/account">Cancel</Link>
          </Button>
        </div>
      </form>
    </section>
  );
}

function ChangePassword({ email, startOpen }: { email: string; startOpen: boolean }) {
  const change = useChangePassword();
  const [open, setOpen] = useState(startOpen);
  const [formError, setFormError] = useState<string | null>(null);
  const toggle = useRef<HTMLButtonElement>(null);
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors },
  } = useForm<ChangePasswordInput>({
    resolver: zodResolver(changePasswordSchema),
    defaultValues: { current_password: "", new_password: "" },
    mode: "onTouched",
  });

  // When the form closes, keyboard focus goes back to the button that opened it.
  const wasOpen = useRef(false);
  useEffect(() => {
    if (wasOpen.current && !open) toggle.current?.focus();
    wasOpen.current = open;
  }, [open]);

  const close = () => {
    setOpen(false);
    setFormError(null);
    reset();
  };

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await change.mutateAsync(values);
      close();
      toast.success("Your password has been changed.");
    } catch (error) {
      setFormError(showServerError(error, setError, ["current_password", "new_password"]));
    }
  });

  return (
    <section
      id={PASSWORD_SECTION_ID}
      aria-labelledby="password-title"
      className="mt-10 scroll-mt-28 border border-white/10 bg-ink-soft p-6 sm:p-10"
    >
      <h2 id="password-title" className="font-display text-3xl text-white">
        Password
      </h2>
      <p className="mt-2 text-sm text-silver">
        Changing it logs you out everywhere else, such as on another phone or computer. You stay logged in here.
      </p>

      {open ? (
        <form noValidate onSubmit={onSubmit} className="mt-8 space-y-6">
          {formError && <FormAlert>{formError}</FormAlert>}
          {/* Tells password managers which account the new password belongs to. */}
          <input type="email" name="username" autoComplete="username" value={email} readOnly hidden />
          <Field
            id="password_current"
            label="Current password"
            hint={
              <Link to="/account/forgot-password" className="text-gold hover:underline">
                Forgot password?
              </Link>
            }
            error={errors.current_password?.message}
          >
            <PasswordInput
              id="password_current"
              autoComplete="current-password"
              autoFocus
              {...register("current_password")}
              {...fieldA11y("password_current", errors.current_password)}
            />
          </Field>
          <Field id="new_password" label="New password" hint="At least 12 characters" error={errors.new_password?.message}>
            <PasswordInput
              id="new_password"
              autoComplete="new-password"
              {...register("new_password")}
              {...fieldA11y("new_password", errors.new_password)}
            />
          </Field>
          <div className="flex flex-wrap items-center gap-4">
            <SubmitButton
              pending={change.isPending}
              label="Save new password"
              pendingLabel="Saving…"
              className="sm:w-auto"
            />
            <Button type="button" variant="ghost" size="lg" onClick={close}>
              Cancel
            </Button>
          </div>
        </form>
      ) : (
        <Button ref={toggle} variant="outline" className="mt-8" onClick={() => setOpen(true)}>
          Change password
        </Button>
      )}
    </section>
  );
}

function DeleteAccount({ onStart, onDeleted, onFailed }: { onStart: () => void; onDeleted: () => void; onFailed: () => void }) {
  const remove = useDeleteAccount();
  const { data: business } = useBusinessSettings();
  const { data: appointments } = useMyAppointments(true);
  const [confirming, setConfirming] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors },
  } = useForm<DeleteAccountInput>({
    resolver: zodResolver(deleteAccountSchema),
    defaultValues: { password: "" },
  });

  const upcoming = appointments?.upcoming.length ?? 0;
  const retentionMonths = Math.round((business?.data_retention_days ?? 730) / 30);

  const onSubmit = handleSubmit(async ({ password }) => {
    setFormError(null);
    onStart();
    try {
      await remove.mutateAsync(password);
      onDeleted();
    } catch (error) {
      onFailed();
      setFormError(showServerError(error, setError, ["password"]));
    }
  });

  return (
    <section id={DELETE_SECTION_ID} aria-labelledby="delete-title" className="mt-10 scroll-mt-28 border border-destructive/30 p-6 sm:p-10">
      <h2 id="delete-title" className="font-display text-3xl text-white">
        Delete your account
      </h2>
      <div className="mt-4 space-y-3 text-sm leading-relaxed text-silver">
        <p>
          This removes your log-in and saved details straight away and can't be undone. You can always book as a guest
          or sign up again later.
        </p>
        <p>
          Appointments you've booked stay in our schedule with the details you gave when booking, so we still know
          who's coming.{" "}
          {upcoming > 0 && (
            <strong className="text-white">
              {upcoming === 1
                ? "Your upcoming appointment stays booked: deleting your account doesn't cancel it."
                : `Your ${upcoming} upcoming appointments stay booked: deleting your account doesn't cancel them.`}{" "}
            </strong>
          )}
          Like every booking, they're anonymised about {retentionMonths} months after the visit. To cancel an
          appointment or have your bookings erased sooner,{" "}
          {business ? (
            <>
              call us on {business.phone} or email{" "}
              <a href={`mailto:${business.email}`} className="text-gold hover:underline">
                {business.email}
              </a>
            </>
          ) : (
            "contact us"
          )}
          .
        </p>
      </div>

      {confirming ? (
        <form noValidate onSubmit={onSubmit} className="mt-8 space-y-6">
          {formError && <FormAlert>{formError}</FormAlert>}
          <Field id="delete_password" label="Your password" hint="To confirm it's you" error={errors.password?.message}>
            <PasswordInput
              id="delete_password"
              autoComplete="current-password"
              autoFocus
              {...register("password")}
              {...fieldA11y("delete_password", errors.password)}
            />
          </Field>
          <div className="flex flex-wrap items-center gap-4">
            <SubmitButton
              variant="destructive"
              pending={remove.isPending}
              label="Delete my account permanently"
              pendingLabel="Deleting…"
              className="sm:w-auto"
            />
            <Button
              type="button"
              variant="ghost"
              size="lg"
              onClick={() => {
                setConfirming(false);
                setFormError(null);
                reset();
              }}
            >
              Keep my account
            </Button>
          </div>
        </form>
      ) : (
        <Button
          variant="outline"
          className="mt-8 border-destructive/50 hover:border-destructive hover:text-white"
          onClick={() => setConfirming(true)}
        >
          Delete account
        </Button>
      )}
    </section>
  );
}

export function AccountSettingsPage() {
  usePageTitle("Account settings");
  const session = useSession();
  const navigate = useNavigate();
  const { hash } = useLocation();
  const [leaving, setLeaving] = useState(false);
  const customer = session.data?.customer;

  // "Change password" and "Delete account" on the account page link straight to their section.
  const scrolled = useRef(false);
  useEffect(() => {
    const target = hash.slice(1);
    if (!customer || scrolled.current || ![PASSWORD_SECTION_ID, DELETE_SECTION_ID].includes(target)) return;
    scrolled.current = true;
    document.getElementById(target)?.scrollIntoView({ block: "start" });
  }, [customer, hash]);

  if (session.isPending) {
    return (
      <div className="flex min-h-svh items-center justify-center pt-20">
        <Spinner label="Loading your account" />
      </div>
    );
  }
  if (!customer) {
    // Just deleted: the home page is on its way. Otherwise ask to log in.
    return leaving ? null : <Navigate to="/account/login?next=/account/settings" replace />;
  }

  return (
    <div className="pt-32 pb-24 sm:pt-40">
      <div className="container-page max-w-3xl">
        <Link to="/account" className="inline-flex items-center gap-2 text-sm text-silver transition-colors hover:text-gold">
          <ArrowLeft className="size-4" aria-hidden="true" /> My account
        </Link>
        <header className="mt-6 mb-10">
          <p className="eyebrow flex items-center gap-4">
            <span className="hairline" aria-hidden="true" />
            My account
          </p>
          <h1 className="display mt-5 text-5xl text-white sm:text-6xl">Account settings</h1>
        </header>

        <DetailsForm key={`${customer.name}|${customer.email}|${customer.phone}`} customer={customer} />
        <ChangePassword email={customer.email} startOpen={hash === `#${PASSWORD_SECTION_ID}`} />
        <DeleteAccount
          onStart={() => setLeaving(true)}
          onFailed={() => setLeaving(false)}
          onDeleted={() => {
            toast.success("Your account has been deleted.");
            navigate("/", { replace: true });
          }}
        />
      </div>
    </div>
  );
}
