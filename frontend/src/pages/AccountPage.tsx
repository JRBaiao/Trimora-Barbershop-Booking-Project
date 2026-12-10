import { CalendarPlus, CalendarX2, LogOut, Pencil, Phone, Scissors } from "lucide-react";
import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router";
import { toast } from "sonner";

import { EmptyState, ErrorState, Spinner } from "@/components/common/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { downloadIcs } from "@/lib/calendar";
import { firstName, formatDuration, formatLongDate, formatPrice, formatTimeRange, telHref } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";
import { useBusinessSettings, useLogout, useMyAppointments, useSession } from "@/lib/queries";
import type { AppointmentConfirmation, BusinessSettings, Customer } from "@/lib/types";

const STATUS_LABELS: Record<AppointmentConfirmation["status"], string> = {
  CONFIRMED: "Booked",
  COMPLETED: "Completed",
  CANCELLED: "Cancelled",
  NO_SHOW: "Missed",
};

function UpcomingAppointment({
  appointment,
  business,
}: {
  appointment: AppointmentConfirmation;
  business?: BusinessSettings;
}) {
  const tz = appointment.timezone;
  return (
    <li className="border border-white/10 bg-ink-soft p-6 sm:p-8">
      <div className="flex flex-wrap items-start justify-between gap-6">
        <div>
          <p className="eyebrow">{formatLongDate(appointment.start, tz)}</p>
          <p className="mt-2 font-display text-4xl text-white">{formatTimeRange(appointment.start, appointment.end, tz)}</p>
          <p className="mt-2 text-silver">
            {appointment.service.name} with {appointment.barber.full_name} · {formatDuration(appointment.duration_minutes)}
          </p>
        </div>
        <div className="text-right">
          <p className="font-display text-3xl text-white">{formatPrice(appointment.price)}</p>
          <p className="text-xs text-silver">Pay at the shop</p>
        </div>
      </div>
      <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-white/8 pt-5">
        <p className="text-sm text-silver">
          Reference <span className="font-mono tracking-wider text-gold">{appointment.reference}</span>
        </p>
        <Button variant="outline" size="sm" onClick={() => downloadIcs(appointment, business)}>
          <CalendarPlus /> Add to calendar
        </Button>
      </div>
    </li>
  );
}

function PastAppointment({ appointment }: { appointment: AppointmentConfirmation }) {
  const tz = appointment.timezone;
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 py-4">
      <div className="min-w-0">
        <p className="text-white">
          {appointment.service.name} <span className="text-silver">with {appointment.barber.full_name}</span>
        </p>
        <p className="text-sm text-silver">
          {formatLongDate(appointment.start, tz)} · {formatTimeRange(appointment.start, appointment.end, tz)}
        </p>
      </div>
      <div className="flex items-center gap-4">
        <Badge variant={appointment.status === "COMPLETED" ? "default" : "outline"}>
          {STATUS_LABELS[appointment.status]}
        </Badge>
        <span className="w-16 text-right text-silver">{formatPrice(appointment.price)}</span>
      </div>
    </li>
  );
}

function Appointments({ business }: { business?: BusinessSettings }) {
  const appointments = useMyAppointments(true);

  if (appointments.isPending) {
    return (
      <div className="space-y-4" aria-busy="true">
        <Skeleton className="h-44 w-full" />
        <Skeleton className="h-44 w-full" />
      </div>
    );
  }
  if (appointments.isError) {
    return (
      <ErrorState
        title="We couldn't load your appointments"
        message={appointments.error.message}
        onRetry={() => appointments.refetch()}
      />
    );
  }

  const { upcoming, past } = appointments.data;
  return (
    <>
      <section aria-labelledby="upcoming-title">
        <h2 id="upcoming-title" className="font-display text-3xl text-white">
          Upcoming
        </h2>
        {upcoming.length ? (
          <ul className="mt-6 space-y-4">
            {upcoming.map((appointment) => (
              <UpcomingAppointment key={appointment.reference} appointment={appointment} business={business} />
            ))}
          </ul>
        ) : (
          <EmptyState
            className="mt-6"
            icon={<Scissors className="size-8 text-gold" aria-hidden="true" />}
            title="No upcoming appointments"
          >
            <p>Time for a fresh cut? Your details are saved, so booking takes a minute.</p>
            <Button asChild className="mt-6">
              <Link to="/book">Book an appointment</Link>
            </Button>
          </EmptyState>
        )}
      </section>

      {past.length > 0 && (
        <section aria-labelledby="past-title" className="mt-14">
          <h2 id="past-title" className="font-display text-3xl text-white">
            Past and cancelled
          </h2>
          <ul className="mt-4 divide-y divide-white/8 border-y border-white/8">
            {past.map((appointment) => (
              <PastAppointment key={appointment.reference} appointment={appointment} />
            ))}
          </ul>
        </section>
      )}
      <p className="mt-8 text-sm text-silver/80">
        Only appointments booked while you were logged in appear here.
      </p>
    </>
  );
}

function SideCards({ customer, business }: { customer: Customer; business?: BusinessSettings }) {
  return (
    <div className="space-y-6">
      <section aria-labelledby="details-title" className="border border-white/10 bg-ink-soft p-6 sm:p-8">
        <h2 id="details-title" className="eyebrow">
          Your details
        </h2>
        <dl className="mt-4 divide-y divide-white/8 text-sm">
          {[
            ["Name", customer.name],
            ["Email", customer.email],
            ["Phone", customer.phone],
          ].map(([label, value]) => (
            <div key={label} className="flex gap-4 py-3">
              <dt className="w-16 shrink-0 text-silver">{label}</dt>
              <dd className="min-w-0 flex-1 break-words text-white">{value}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-4 text-xs leading-relaxed text-silver">These fill in the booking form for you.</p>
        <div className="mt-5 flex flex-wrap items-center gap-x-5 gap-y-3">
          <Button asChild variant="outline" size="sm">
            <Link to="/account/settings">
              <Pencil /> Edit details
            </Link>
          </Button>
          <Link
            to="/account/settings#password"
            className="text-xs text-silver underline underline-offset-4 transition-colors hover:text-gold"
          >
            Change password
          </Link>
          <Link
            to="/account/settings#delete-account"
            className="text-xs text-silver underline underline-offset-4 transition-colors hover:text-gold"
          >
            Delete account
          </Link>
        </div>
      </section>

      <section aria-labelledby="change-title" className="border border-white/10 p-6 sm:p-8">
        <CalendarX2 className="size-6 text-gold" aria-hidden="true" />
        <h2 id="change-title" className="mt-4 font-display text-2xl text-white">
          Need to cancel or reschedule?
        </h2>
        <p className="mt-3 text-sm leading-relaxed text-silver">
          Call us or reply to your confirmation email, quoting your booking reference. Please give us at least{" "}
          {business?.cancellation_notice_hours ?? 24} hours' notice.
        </p>
        {business?.phone && (
          <Button asChild variant="outline" size="sm" className="mt-5">
            <a href={telHref(business.phone)}>
              <Phone /> {business.phone}
            </a>
          </Button>
        )}
      </section>
    </div>
  );
}

export function AccountPage() {
  usePageTitle("My account");
  const session = useSession();
  const { data: business } = useBusinessSettings();
  const logout = useLogout();
  const navigate = useNavigate();
  const [loggingOut, setLoggingOut] = useState(false);
  const customer = session.data?.customer;

  if (session.isPending) {
    return (
      <div className="flex min-h-svh items-center justify-center pt-20">
        <Spinner label="Loading your account" />
      </div>
    );
  }
  if (!customer) {
    // Just logged out: the home page is on its way. Otherwise ask to log in.
    return loggingOut ? null : <Navigate to="/account/login?next=/account" replace />;
  }

  async function handleLogout() {
    setLoggingOut(true);
    try {
      await logout.mutateAsync();
      toast.success("You're logged out. See you next time.");
      navigate("/", { replace: true });
    } catch {
      setLoggingOut(false);
      toast.error("We couldn't log you out", { description: "Please check your connection and try again." });
    }
  }

  return (
    <div className="pt-32 pb-24 sm:pt-40">
      <div className="container-page">
        <header className="flex flex-col justify-between gap-8 border-b border-white/10 pb-10 md:flex-row md:items-end">
          <div>
            <p className="eyebrow flex items-center gap-4">
              <span className="hairline" aria-hidden="true" />
              My account
            </p>
            <h1 className="display mt-5 text-5xl text-white sm:text-6xl">Hello, {firstName(customer.name)}.</h1>
            <p className="mt-4 text-silver">Your appointments at {business?.name ?? "Trimora"}, all in one place.</p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Button asChild size="lg">
              <Link to="/book">Book an appointment</Link>
            </Button>
            <Button variant="ghost" size="lg" onClick={handleLogout} disabled={logout.isPending}>
              <LogOut /> Log out
            </Button>
          </div>
        </header>

        <div className="mt-12 grid gap-12 lg:grid-cols-12">
          <div className="lg:col-span-8">
            <Appointments business={business} />
          </div>
          <aside className="lg:col-span-4">
            <SideCards customer={customer} business={business} />
          </aside>
        </div>
      </div>
    </div>
  );
}
