import { ArrowLeft, LoaderCircle, Pencil, Wallet } from "lucide-react";
import type { ReactNode, Ref } from "react";

import { Button } from "@/components/ui/button";
import { formatCalendarDate, formatDuration, formatPrice, formatTimeRange } from "@/lib/format";
import type { CustomerDetailsInput } from "@/lib/booking-schema";
import type { BusinessSettings, Service, Slot } from "@/lib/types";

import { StepHeading } from "./StepHeading";
import type { Step } from "./useBookingFlow";

interface StepSummaryProps {
  service: Service;
  barberLabel: string;
  date: string;
  slot: Slot;
  details: CustomerDetailsInput;
  settings: BusinessSettings | undefined;
  isSubmitting: boolean;
  onEdit: (step: Step) => void;
  onConfirm: () => void;
  onBack: () => void;
  headingRef?: Ref<HTMLHeadingElement>;
}

function Row({ label, children, onEdit, editLabel }: { label: string; children: ReactNode; onEdit?: () => void; editLabel?: string }) {
  return (
    <div className="flex items-start justify-between gap-6 py-4">
      <dt className="w-32 shrink-0 text-sm text-silver">{label}</dt>
      <dd className="flex-1 text-white">{children}</dd>
      {onEdit && (
        <button
          type="button"
          onClick={onEdit}
          className="inline-flex shrink-0 items-center gap-1 rounded-sm text-xs font-semibold text-gold hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-gold"
        >
          <Pencil className="size-3" aria-hidden="true" /> Edit<span className="sr-only"> {editLabel}</span>
        </button>
      )}
    </div>
  );
}

export function StepSummary({
  service,
  barberLabel,
  date,
  slot,
  details,
  settings,
  isSubmitting,
  onEdit,
  onConfirm,
  onBack,
  headingRef,
}: StepSummaryProps) {
  return (
    <section>
      <StepHeading ref={headingRef} step={5} title="Review & confirm">
        Please check everything before confirming your appointment.
      </StepHeading>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="border border-white/10 bg-ink-soft px-6 py-2">
          <h3 className="eyebrow pt-4 pb-2">Appointment</h3>
          <dl className="divide-y divide-white/8">
            <Row label="Service" onEdit={() => onEdit(1)} editLabel="service">
              {service.name}
            </Row>
            <Row label="Barber" onEdit={() => onEdit(2)} editLabel="barber">
              {barberLabel}
            </Row>
            <Row label="Date" onEdit={() => onEdit(3)} editLabel="date and time">
              {formatCalendarDate(date, { year: "numeric" })}
            </Row>
            <Row label="Time">{formatTimeRange(slot.start, slot.end)}</Row>
            <Row label="Duration">{formatDuration(service.duration_minutes)}</Row>
            <Row label="Total price">
              <span className="font-display text-2xl text-gold">{formatPrice(service.price)}</span>
            </Row>
          </dl>
        </div>

        <div className="border border-white/10 bg-ink-soft px-6 py-2">
          <h3 className="eyebrow pt-4 pb-2">Your details</h3>
          <dl className="divide-y divide-white/8">
            <Row label="Name" onEdit={() => onEdit(4)} editLabel="your details">
              {details.customer_name}
            </Row>
            <Row label="Email">
              <span className="break-all">{details.customer_email}</span>
            </Row>
            <Row label="Phone">{details.customer_phone}</Row>
            {details.notes && <Row label="Notes">{details.notes}</Row>}
            {settings && (
              <Row label="Address">
                {settings.name}
                <br />
                <span className="text-sm text-silver">{settings.full_address}</span>
              </Row>
            )}
          </dl>
        </div>
      </div>

      <div className="mt-6 flex items-start gap-4 border-l-2 border-gold bg-gold/[0.07] p-6">
        <Wallet className="mt-0.5 size-6 shrink-0 text-gold" aria-hidden="true" />
        <div>
          <p className="font-semibold text-white">
            No online payment is required. You will pay directly at the barbershop after your appointment.
          </p>
          {settings && (
            <p className="mt-2 text-sm text-silver">
              Need to change plans? Cancel or reschedule free of charge up to {settings.cancellation_notice_hours} hours
              before your appointment.
            </p>
          )}
        </div>
      </div>

      <div className="mt-10 flex flex-col-reverse gap-4 border-t border-white/10 pt-8 sm:flex-row sm:items-center sm:justify-between">
        <Button type="button" variant="ghost" onClick={onBack} className="self-start px-0 hover:bg-transparent" disabled={isSubmitting}>
          <ArrowLeft /> Back
        </Button>
        <Button size="lg" onClick={onConfirm} disabled={isSubmitting} aria-busy={isSubmitting} className="min-w-56">
          {isSubmitting ? (
            <>
              <LoaderCircle className="animate-spin" aria-hidden="true" /> Confirming…
            </>
          ) : (
            "Confirm booking"
          )}
        </Button>
      </div>
    </section>
  );
}
