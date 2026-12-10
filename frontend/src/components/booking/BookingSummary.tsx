import { CalendarDays, Clock, Scissors, UserRound } from "lucide-react";

import { formatCalendarDate, formatDuration, formatPrice, formatTimeRange } from "@/lib/format";
import type { Service, Slot } from "@/lib/types";
import { cn } from "@/lib/utils";

interface BookingSummaryProps {
  service?: Service;
  barberLabel?: string;
  date: string | null;
  slot: Slot | null;
  compact?: boolean;
}

export function BookingSummary({ service, barberLabel, date, slot, compact }: BookingSummaryProps) {
  const rows = [
    { icon: Scissors, label: "Service", value: service ? `${service.name} · ${formatDuration(service.duration_minutes)}` : null },
    { icon: UserRound, label: "Barber", value: barberLabel ?? null },
    { icon: CalendarDays, label: "Date", value: date ? formatCalendarDate(date, { year: "numeric" }) : null },
    { icon: Clock, label: "Time", value: slot ? formatTimeRange(slot.start, slot.end) : null },
  ];

  if (compact) {
    const chosen = rows.filter((row) => row.value).map((row) => row.value);
    if (!chosen.length) return null;
    return (
      <div className="mb-8 flex items-center justify-between gap-4 border border-white/10 bg-ink-soft px-4 py-3 text-sm">
        <p className="min-w-0 truncate text-silver">{chosen.join(" · ")}</p>
        {service && <p className="shrink-0 font-display text-xl text-gold">{formatPrice(service.price)}</p>}
      </div>
    );
  }

  return (
    <aside aria-label="Booking summary" className="sticky top-28 border border-white/10 bg-ink-soft p-7">
      <p className="eyebrow">Your booking</p>
      <dl className="mt-6 space-y-5">
        {rows.map(({ icon: Icon, label, value }) => (
          <div key={label} className="flex gap-4">
            <Icon className={cn("mt-0.5 size-4 shrink-0", value ? "text-gold" : "text-white/25")} aria-hidden="true" />
            <div className="min-w-0">
              <dt className="text-xs font-semibold tracking-[0.15em] text-silver uppercase">{label}</dt>
              <dd className={cn("mt-1 text-[0.95rem]", value ? "text-white" : "text-white/30")}>{value ?? "Not selected yet"}</dd>
            </div>
          </div>
        ))}
      </dl>
      <div className="mt-7 flex items-baseline justify-between border-t border-white/10 pt-6">
        <span className="text-sm text-silver">Total</span>
        <span className="font-display text-4xl text-white">{service ? formatPrice(service.price) : "—"}</span>
      </div>
      <p className="mt-3 text-xs leading-relaxed text-silver">Payable at the barbershop after your appointment.</p>
    </aside>
  );
}
