import { zodResolver } from "@hookform/resolvers/zod";
import { CalendarCheck, MailCheck, UserRoundCheck, Zap } from "lucide-react";
import { type ReactNode, useEffect, useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from "react-router";
import { toast } from "sonner";

import { Field } from "@/components/forms/Field";
import { fieldA11y } from "@/components/forms/field-a11y";
import { FormAlert } from "@/components/forms/FormAlert";
import { PasswordInput } from "@/components/forms/PasswordInput";
import { SubmitButton } from "@/components/forms/SubmitButton";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  type ForgotPasswordInput,
  type ForgotPasswordValues,
  type LoginInput,
  type LoginValues,
  type RegisterInput,
  type RegisterValues,
  type ResetPasswordInput,
  type ResetPasswordValues,
  forgotPasswordSchema,
  loginSchema,
  registerSchema,
  resetPasswordSchema,
  safeNextPath,
} from "@/lib/account-schema";
import { ApiError } from "@/lib/api";
import { STAFF_LOGIN_URL } from "@/lib/content";
import { showServerError } from "@/lib/form-errors";
import { firstName } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";
import {
  useBusinessSettings,
  useConfirmPasswordReset,
  useLogin,
  useRegister,
  useRequestPasswordReset,
  useSession,
} from "@/lib/queries";

// ---------------------------------------------------------------- building blocks

function AuthLayout({
  eyebrow,
  title,
  intro,
  aside,
  below,
  children,
}: {
  eyebrow: string;
  title: string;
  intro: ReactNode;
  aside?: ReactNode;
  below?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="pt-32 pb-24 sm:pt-40">
      <div className="container-page grid gap-12 lg:grid-cols-12 lg:gap-16">
        <div className="lg:col-span-5">
          <p className="eyebrow flex items-center gap-4">
            <span className="hairline" aria-hidden="true" />
            {eyebrow}
          </p>
          <h1 className="display mt-5 text-5xl text-white sm:text-6xl">{title}</h1>
          <p className="mt-5 max-w-md text-lg leading-relaxed text-silver">{intro}</p>
          {aside}
        </div>
        <div className="lg:col-span-6 lg:col-start-7">
          <div className="border border-white/10 bg-ink-soft p-6 sm:p-10">{children}</div>
          {below}
        </div>
      </div>
    </div>
  );
}

const BENEFITS = [
  { icon: Zap, text: "Your name, email and phone filled in every time you book." },
  { icon: CalendarCheck, text: "Your upcoming and past appointments in one place." },
  { icon: UserRoundCheck, text: "Completely optional: you can always book without an account." },
];

function Benefits() {
  return (
    <ul className="mt-10 hidden space-y-5 sm:block">
      {BENEFITS.map(({ icon: Icon, text }) => (
        <li key={text} className="flex items-start gap-4 text-silver">
          <span className="flex size-10 shrink-0 items-center justify-center rounded-full border border-gold/40 text-gold">
            <Icon className="size-4" aria-hidden="true" />
          </span>
          <span className="pt-2">{text}</span>
        </li>
      ))}
    </ul>
  );
}

function StaffLoginHint() {
  if (!STAFF_LOGIN_URL) return null;
  return (
    <p className="mt-6 text-center text-xs text-silver/80">
      Barber or staff member?{" "}
      <a href={STAFF_LOGIN_URL} className="text-silver underline underline-offset-4 transition-colors hover:text-gold">
        Use the staff login
      </a>
      .
    </p>
  );
}

/** Keep `?next=` when moving between the log-in and sign-up pages. */
function withNext(path: string, next: string | null) {
  return next ? `${path}?${new URLSearchParams({ next })}` : path;
}

// --------------------------------------------------------------------- log in

export function LoginPage() {
  usePageTitle("Log in");
  const [params] = useSearchParams();
  const nextParam = params.get("next");
  const { data: session } = useSession();
  const login = useLogin();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<LoginInput, unknown, LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
    mode: "onTouched",
  });

  // Logged in (now, or already): carry on to where the customer was going.
  if (session?.customer) return <Navigate to={safeNextPath(nextParam)} replace />;

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      const result = await login.mutateAsync(values);
      toast.success(`Welcome back, ${firstName(result.customer?.name ?? "")}.`);
    } catch (error) {
      setFormError(showServerError(error, setError, ["email", "password"]));
    }
  });

  return (
    <AuthLayout
      eyebrow="Your account"
      title="Welcome back"
      intro="Log in to book in seconds with your saved details and keep track of your appointments."
      aside={<Benefits />}
      below={<StaffLoginHint />}
    >
      <form noValidate onSubmit={onSubmit} className="space-y-6">
        {formError && <FormAlert>{formError}</FormAlert>}
        <Field id="email" label="Email address" error={errors.email?.message}>
          <Input
            id="email"
            type="email"
            inputMode="email"
            autoComplete="email"
            {...register("email")}
            {...fieldA11y("email", errors.email)}
          />
        </Field>
        <Field
          id="password"
          label="Password"
          hint={
            <Link to="/account/forgot-password" className="text-gold underline-offset-4 hover:underline">
              Forgot password?
            </Link>
          }
          error={errors.password?.message}
        >
          <PasswordInput
            id="password"
            autoComplete="current-password"
            {...register("password")}
            {...fieldA11y("password", errors.password)}
          />
        </Field>
        <SubmitButton pending={login.isPending} label="Log in" pendingLabel="Logging in…" />
      </form>
      <p className="mt-8 border-t border-white/8 pt-6 text-center text-sm text-silver">
        New here?{" "}
        <Link to={withNext("/account/register", nextParam)} className="font-semibold text-gold hover:underline">
          Create an account
        </Link>
      </p>
    </AuthLayout>
  );
}

// -------------------------------------------------------------------- sign up

export function RegisterPage() {
  usePageTitle("Create an account");
  const [params] = useSearchParams();
  const nextParam = params.get("next");
  const { data: session } = useSession();
  const { data: business } = useBusinessSettings();
  const signUp = useRegister();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    control,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<RegisterInput, unknown, RegisterValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: { name: "", email: "", phone: "", password: "", accept_privacy: false },
    mode: "onTouched",
  });

  if (session?.customer) return <Navigate to={safeNextPath(nextParam)} replace />;

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      const result = await signUp.mutateAsync(values);
      toast.success(`Welcome to ${business?.name ?? "Trimora"}, ${firstName(result.customer?.name ?? "")}.`);
    } catch (error) {
      setFormError(showServerError(error, setError, ["name", "email", "phone", "password", "accept_privacy"]));
    }
  });

  return (
    <AuthLayout
      eyebrow="Your account"
      title="Create your account"
      intro="Save your details once and book your next visit in a few taps."
      aside={<Benefits />}
    >
      <form noValidate onSubmit={onSubmit} className="space-y-6">
        {formError && <FormAlert>{formError}</FormAlert>}
        <Field id="name" label="Full name" error={errors.name?.message}>
          <Input id="name" autoComplete="name" {...register("name")} {...fieldA11y("name", errors.name)} />
        </Field>
        <Field id="email" label="Email address" hint="For confirmations and log-in" error={errors.email?.message}>
          <Input
            id="email"
            type="email"
            inputMode="email"
            autoComplete="email"
            {...register("email")}
            {...fieldA11y("email", errors.email)}
          />
        </Field>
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
        <Field id="password" label="Password" hint="At least 12 characters" error={errors.password?.message}>
          <PasswordInput
            id="password"
            autoComplete="new-password"
            {...register("password")}
            {...fieldA11y("password", errors.password)}
          />
        </Field>

        <div className="space-y-2">
          <div className="flex items-start gap-3 rounded-md border border-white/10 bg-ink p-5">
            <Controller
              control={control}
              name="accept_privacy"
              render={({ field }) => (
                <Checkbox
                  id="accept_privacy"
                  ref={field.ref}
                  checked={field.value}
                  onCheckedChange={(value) => field.onChange(value === true)}
                  onBlur={field.onBlur}
                  className="mt-0.5"
                  {...fieldA11y("accept_privacy", errors.accept_privacy)}
                />
              )}
            />
            <Label htmlFor="accept_privacy" className="text-sm leading-relaxed font-normal text-silver">
              I have read the{" "}
              <Link to="/privacy" target="_blank" rel="noopener" className="text-gold underline underline-offset-4">
                privacy notice
              </Link>
              , which explains what we keep for my account.
            </Label>
          </div>
          {errors.accept_privacy && (
            <p id="accept_privacy-error" className="text-sm text-destructive">
              {errors.accept_privacy.message}
            </p>
          )}
        </div>

        <SubmitButton pending={signUp.isPending} label="Create account" pendingLabel="Creating your account…" />
      </form>
      <p className="mt-8 border-t border-white/8 pt-6 text-center text-sm text-silver">
        Already have an account?{" "}
        <Link to={withNext("/account/login", nextParam)} className="font-semibold text-gold hover:underline">
          Log in
        </Link>
      </p>
    </AuthLayout>
  );
}

// ------------------------------------------------------------ forgot password

export function ForgotPasswordPage() {
  usePageTitle("Forgot your password?");
  const requestReset = useRequestPasswordReset();
  const [sent, setSent] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<ForgotPasswordInput, unknown, ForgotPasswordValues>({
    resolver: zodResolver(forgotPasswordSchema),
    defaultValues: { email: "" },
    mode: "onTouched",
  });

  const onSubmit = handleSubmit(async ({ email }) => {
    setFormError(null);
    try {
      const { detail } = await requestReset.mutateAsync(email);
      setSent(detail);
    } catch (error) {
      setFormError(showServerError(error, setError, ["email"]));
    }
  });

  return (
    <AuthLayout
      eyebrow="Your account"
      title="Forgot your password?"
      intro="It happens. Enter the email address of your account and we'll send you a link to choose a new one."
    >
      {sent ? (
        <div role="status" className="space-y-5">
          <MailCheck className="size-10 text-gold" aria-hidden="true" />
          <h2 className="font-display text-3xl text-white">Check your inbox</h2>
          <p className="text-silver">{sent}</p>
          <p className="text-sm text-silver">
            Nothing after a few minutes? Check your spam folder, or make sure you used the address you signed up with.
          </p>
          <Button asChild variant="outline">
            <Link to="/account/login">Back to log in</Link>
          </Button>
        </div>
      ) : (
        <form noValidate onSubmit={onSubmit} className="space-y-6">
          {formError && <FormAlert>{formError}</FormAlert>}
          <Field id="email" label="Email address" error={errors.email?.message}>
            <Input
              id="email"
              type="email"
              inputMode="email"
              autoComplete="email"
              {...register("email")}
              {...fieldA11y("email", errors.email)}
            />
          </Field>
          <SubmitButton pending={requestReset.isPending} label="Send reset link" pendingLabel="Sending…" />
          <p className="text-center text-sm text-silver">
            Remembered it?{" "}
            <Link to="/account/login" className="font-semibold text-gold hover:underline">
              Log in
            </Link>
          </p>
        </form>
      )}
    </AuthLayout>
  );
}

// ------------------------------------------------------------- reset password

export function ResetPasswordPage() {
  usePageTitle("Choose a new password");
  const location = useLocation();
  const navigate = useNavigate();
  const confirmReset = useConfirmPasswordReset();
  // The emailed link carries its token after "#", which browsers never send
  // to the server. Read it once, then tidy it out of the address bar.
  const [link] = useState(() => {
    const params = new URLSearchParams(location.hash.replace(/^#/, ""));
    return { uid: params.get("uid") ?? "", token: params.get("token") ?? "" };
  });
  const [linkError, setLinkError] = useState<string | null>(
    link.uid && link.token ? null : "This link is incomplete. Please open the full link from your email, or ask for a new one.",
  );
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<ResetPasswordInput, unknown, ResetPasswordValues>({
    resolver: zodResolver(resetPasswordSchema),
    defaultValues: { password: "" },
    mode: "onTouched",
  });

  useEffect(() => {
    if (location.hash) navigate({ pathname: location.pathname, search: location.search }, { replace: true });
  }, [location.hash, location.pathname, location.search, navigate]);

  const onSubmit = handleSubmit(async ({ password }) => {
    setFormError(null);
    try {
      await confirmReset.mutateAsync({ ...link, password });
      toast.success("Your password has been changed. You're logged in.");
      navigate("/account", { replace: true });
    } catch (error) {
      if (error instanceof ApiError && error.code === "invalid_reset_link") setLinkError(error.message);
      else setFormError(showServerError(error, setError, ["password"]));
    }
  });

  return (
    <AuthLayout eyebrow="Your account" title="Choose a new password" intro="Pick something you don't use on other websites.">
      {linkError ? (
        <div className="space-y-5">
          <FormAlert>{linkError}</FormAlert>
          <Button asChild>
            <Link to="/account/forgot-password">Send me a new link</Link>
          </Button>
        </div>
      ) : (
        <form noValidate onSubmit={onSubmit} className="space-y-6">
          {formError && <FormAlert>{formError}</FormAlert>}
          <Field id="password" label="New password" hint="At least 12 characters" error={errors.password?.message}>
            <PasswordInput
              id="password"
              autoComplete="new-password"
              {...register("password")}
              {...fieldA11y("password", errors.password)}
            />
          </Field>
          <SubmitButton pending={confirmReset.isPending} label="Save new password" pendingLabel="Saving…" />
        </form>
      )}
    </AuthLayout>
  );
}
