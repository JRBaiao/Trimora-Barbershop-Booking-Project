import { CalendarPlus, Check, Copy, MapPin, Phone, Wallet } from "lucide-react";
import type { ReactNode } from "react";
import { motion } from "motion/react";
import { Link, useLocation } from "react-router";
import { toast } from "sonner";

import { EmptyState } from "@/components/common/States";
import { Button } from "@/components/ui/button";
import { bookingStorage } from "@/lib/booking-storage";
import { downloadIcs } from "@/lib/calendar";
import { firstName, formatDuration, formatLongDate, formatPrice, formatTimeRange, telHref } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";
import { useBusinessSettings, useCustomer } from "@/lib/queries";
import type { AppointmentConfirmation } from "@/lib/types";

function DetailList({ title, rows }: { title: string; rows: [string, ReactNode][] }) {
  return (
    <div className="border border-white/10 bg-ink-soft p-6 sm:p-8">
      <h2 className="eyebrow">{title}</h2>
      <dl className="mt-4 divide-y divide-white/8">
        {rows.map(([label, value]) => (
          <div key={label} className="flex gap-6 py-3.5">
            <dt className="w-28 shrink-0 text-sm text-silver">{label}</dt>
            <dd className="min-w-0 flex-1 break-words text-white">{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

export function ConfirmationPage() {
  usePageTitle("Booking confirmed");
  const location = useLocation();
  const { data: business } = useBusinessSettings();
  const customer = useCustomer();
  const confirmation =
    (location.state as { confirmation?: AppointmentConfirmation } | null)?.confirmation ?? bookingStorage.readConfirmation();

  if (!confirmation) {
    return (
      <div className="container-page max-w-2xl pt-40 pb-24">
        <EmptyState title="No recent booking found">
          <p>Your confirmation is in your email inbox. Ready for another visit?</p>
          <Button asChild className="mt-6">
            <Link to="/book">Book an appointment</Link>
          </Button>
        </EmptyState>
      </div>
    );
  }

  const tz = confirmation.timezone;
  const copyReference = async () => {
    try {
      await navigator.clipboard.writeText(confirmation.reference);
      toast.success("Booking reference copied");
    } catch {
      toast.error("Couldn't copy. Please note the reference down.");
    }
  };

  return (
    <div className="pt-32 pb-24 sm:pt-40">
      <div className="container-page max-w-5xl">
        <div className="flex flex-col items-start gap-8 sm:flex-row sm:items-center">
          <motion.div
            initial={{ scale: 0.6, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ type: "spring", stiffness: 220, damping: 18 }}
            className="flex size-20 shrink-0 items-center justify-center rounded-full border border-gold bg-gold/10"
          >
            <Check className="size-9 text-gold" strokeWidth={2.5} aria-hidden="true" />
          </motion.div>
          <div>
            <p className="eyebrow">Booking confirmed</p>
            <h1 className="display mt-3 text-5xl text-white sm:text-6xl">
              You're booked in, {firstName(confirmation.customer.name)}.
            </h1>
            <p className="mt-4 max-w-2xl text-silver" role="status">
              A confirmation has been sent to <span className="text-white">{confirmation.customer.email}</span>. If it
              doesn't arrive within a few minutes, check your spam folder.
            </p>
          </div>
        </div>

        <div className="mt-12 flex flex-col justify-between gap-6 border-y border-white/10 py-8 sm:flex-row sm:items-center">
          <div>
            <p className="text-xs font-semibold tracking-[0.2em] text-silver uppercase">Booking reference</p>
            <p className="mt-2 font-mono text-3xl tracking-[0.12em] text-gold sm:text-4xl">{confirmation.reference}</p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Button variant="outline" onClick={copyReference}>
              <Copy /> Copy reference
            </Button>
            <Button variant="outline" onClick={() => downloadIcs(confirmation, business)}>
              <CalendarPlus /> Add to calendar
            </Button>
          </div>
        </div>

        <div className="mt-10 grid gap-6 lg:grid-cols-2">
          <DetailList
            title="Appointment"
            rows={[
              ["Service", confirmation.service.name],
              ["Barber", confirmation.barber.full_name],
              ["Date", formatLongDate(confirmation.start, tz)],
              ["Time", formatTimeRange(confirmation.start, confirmation.end, tz)],
              ["Duration", formatDuration(confirmation.duration_minutes)],
            ]}
          />
          <DetailList
            title="Your details"
            rows={[
              ["Name", confirmation.customer.name],
              ["Email", confirmation.customer.email],
              ["Phone", confirmation.customer.phone],
              ...(confirmation.notes ? ([["Notes", confirmation.notes]] as [string, ReactNode][]) : []),
            ]}
          />
        </div>

        <div className="mt-6 grid gap-6 lg:grid-cols-2">
          <div className="flex items-start gap-4 border-l-2 border-gold bg-gold/[0.07] p-6 sm:p-8">
            <Wallet className="mt-1 size-6 shrink-0 text-gold" aria-hidden="true" />
            <div>
              <p className="text-sm text-silver">Total payable at the barbershop</p>
              <p className="mt-1 font-display text-5xl text-white">{formatPrice(confirmation.price)}</p>
              <p className="mt-3 text-sm text-silver">
                No online payment is required. You will pay directly at the barbershop after your appointment.
              </p>
            </div>
          </div>
          <div className="flex items-start gap-4 border border-white/10 bg-ink-soft p-6 sm:p-8">
            <MapPin className="mt-1 size-6 shrink-0 text-gold" aria-hidden="true" />
            <div>
              <p className="text-sm text-silver">Where to find us</p>
              <p className="mt-1 text-lg text-white">{business?.name ?? "Trimora"}</p>
              <p className="text-silver">{business?.full_address}</p>
              {business?.maps_url && (
                <a
                  href={business.maps_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-3 inline-block text-sm font-semibold text-gold hover:underline"
                >
                  Get directions<span className="sr-only"> (opens in a new tab)</span>
                </a>
              )}
            </div>
          </div>
        </div>

        <section aria-labelledby="cancel-title" className="mt-6 border border-white/10 p-6 sm:p-8">
          <h2 id="cancel-title" className="font-display text-3xl text-white">
            Need to cancel or reschedule?
          </h2>
          <p className="mt-3 max-w-3xl leading-relaxed text-silver">
            Call us
            {business && (
              <>
                {" "}
                on{" "}
                <a href={telHref(business.phone)} className="text-gold hover:underline">
                  {business.phone}
                </a>
              </>
            )}{" "}
            or reply to your confirmation email, quoting your booking reference{" "}
            <span className="font-mono text-white">{confirmation.reference}</span>. Please give us at least{" "}
            {business?.cancellation_notice_hours ?? 24} hours' notice so we can offer the time to another client.
          </p>
          {business?.cancellation_policy && <p className="mt-3 max-w-3xl text-sm text-silver/80">{business.cancellation_policy}</p>}
          <div className="mt-6 flex flex-wrap gap-3">
            {business && (
              <Button asChild variant="outline">
                <a href={telHref(business.phone)}>
                  <Phone /> Call the barbershop
                </a>
              </Button>
            )}
            {customer && (
              <Button asChild variant="outline">
                <Link to="/account">See all my appointments</Link>
              </Button>
            )}
            <Button asChild variant="ghost">
              <Link to="/">Back to home</Link>
            </Button>
          </div>
        </section>
      </div>
    </div>
  );
}
