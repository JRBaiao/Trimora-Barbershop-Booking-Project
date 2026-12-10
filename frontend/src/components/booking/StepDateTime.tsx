import { CalendarDays, CalendarX2, TriangleAlert } from "lucide-react";
import { type Ref, useMemo } from "react";

import { EmptyState, ErrorState } from "@/components/common/States";
import { Calendar } from "@/components/ui/calendar";
import { Skeleton } from "@/components/ui/skeleton";
import {
  SHOP_TIMEZONE,
  addDays,
  formatCalendarDate,
  fromIsoDate,
  todayInShop,
  toIsoDate,
  weekdayIndex,
} from "@/lib/format";
import { useAvailability } from "@/lib/queries";
import type { Barber, BusinessSettings, Service, Slot } from "@/lib/types";
import { cn } from "@/lib/utils";

import { StepHeading } from "./StepHeading";
import { StepNav } from "./StepNav";
import type { BarberChoice } from "./useBookingFlow";

interface StepDateTimeProps {
  service: Service | undefined;
  barberChoice: BarberChoice;
  barbers: Barber[] | undefined;
  settings: BusinessSettings | undefined;
  date: string | null;
  slot: Slot | null;
  onDate: (date: string) => void;
  onSlot: (slot: Slot) => void;
  onNext: () => void;
  onBack: () => void;
  headingRef?: Ref<HTMLHeadingElement>;
}

const PERIODS = [
  { label: "Morning", test: (time: string) => time < "12:00" },
  { label: "Afternoon", test: (time: string) => time >= "12:00" && time < "17:00" },
  { label: "Evening", test: (time: string) => time >= "17:00" },
];

export function StepDateTime({
  service,
  barberChoice,
  barbers,
  settings,
  date,
  slot,
  onDate,
  onSlot,
  onNext,
  onBack,
  headingRef,
}: StepDateTimeProps) {
  const timeZone = settings?.timezone ?? SHOP_TIMEZONE;
  const today = fromIsoDate(todayInShop(timeZone));
  const lastDay = addDays(today, settings?.booking_window_days ?? 60);
  const barberId = typeof barberChoice === "number" ? barberChoice : null;

  const workingDays = useMemo(() => {
    const relevant = (barbers ?? []).filter((barber) => barberId === null || barber.id === barberId);
    return new Set(relevant.flatMap((barber) => barber.working_days));
  }, [barbers, barberId]);

  const availability = useAvailability(service?.id ?? null, date, barberId);
  const current = availability.data?.date === date ? availability.data : undefined;
  const slots = current?.slots ?? [];
  const groups = PERIODS.map((period) => ({ ...period, slots: slots.filter((item) => period.test(item.time)) })).filter(
    (group) => group.slots.length > 0,
  );
  const selectionLost = Boolean(slot && current && !current.slots.some((item) => item.start === slot.start));

  return (
    <section>
      <StepHeading ref={headingRef} step={3} title="Pick a date & time">
        Times are shown in Brussels time. Greyed-out days are closed or fully unavailable.
      </StepHeading>

      <div className="grid gap-10 xl:grid-cols-[auto_1fr]">
        <div className="self-start border border-white/10 bg-ink-soft p-4 sm:p-6">
          <Calendar
            mode="single"
            selected={date ? fromIsoDate(date) : undefined}
            onSelect={(day) => day && onDate(toIsoDate(day))}
            defaultMonth={date ? fromIsoDate(date) : today}
            startMonth={today}
            endMonth={lastDay}
            disabled={[{ before: today }, { after: lastDay }, (day: Date) => !workingDays.has(weekdayIndex(day))]}
            aria-label="Appointment date"
          />
        </div>

        <div aria-live="polite" aria-busy={availability.isFetching}>
          {!date && (
            <EmptyState icon={<CalendarDays className="size-8 text-gold" aria-hidden="true" />} title="Choose a date">
              Available times will appear here.
            </EmptyState>
          )}

          {date && (
            <>
              <h3 className="font-display text-3xl text-white">{formatCalendarDate(date)}</h3>

              {!current && !availability.isError && (
                <div className="mt-6 grid grid-cols-3 gap-2 sm:grid-cols-4" aria-label="Loading available times">
                  {Array.from({ length: 12 }, (_, index) => (
                    <Skeleton key={index} className="h-12" />
                  ))}
                </div>
              )}

              {availability.isError && (
                <ErrorState
                  className="mt-6"
                  message={availability.error.message}
                  onRetry={() => availability.refetch()}
                />
              )}

              {current && slots.length === 0 && (
                <EmptyState
                  className="mt-6"
                  icon={<CalendarX2 className="size-8 text-gold" aria-hidden="true" />}
                  title="No times left on this day"
                >
                  Please choose another date{barberId ? ", or try “Any available barber”" : ""}.
                </EmptyState>
              )}

              {selectionLost && (
                <p className="mt-6 flex items-start gap-2 rounded-md border border-destructive/40 bg-destructive/10 p-4 text-sm">
                  <TriangleAlert className="mt-0.5 size-4 shrink-0 text-destructive" aria-hidden="true" />
                  The time you picked has just been booked by someone else. Please choose another time.
                </p>
              )}

              {groups.map((group) => (
                <fieldset key={group.label} className="mt-8">
                  <legend className="eyebrow mb-4">{group.label}</legend>
                  <div className="grid grid-cols-3 gap-2 sm:grid-cols-4 lg:grid-cols-5">
                    {group.slots.map((item) => {
                      const checked = slot?.start === item.start;
                      return (
                        <label
                          key={item.start}
                          className={cn(
                            "flex h-12 cursor-pointer items-center justify-center rounded-md border text-[0.95rem] font-semibold tabular-nums transition-colors",
                            "has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-gold has-[:focus-visible]:ring-offset-2 has-[:focus-visible]:ring-offset-ink",
                            checked
                              ? "border-gold bg-gold text-ink"
                              : "border-white/12 text-white hover:border-gold hover:text-gold",
                          )}
                        >
                          <input
                            type="radio"
                            name="slot"
                            value={item.start}
                            checked={checked}
                            onChange={() => onSlot(item)}
                            className="sr-only"
                          />
                          {item.time}
                        </label>
                      );
                    })}
                  </div>
                </fieldset>
              ))}
            </>
          )}
        </div>
      </div>

      <StepNav
        onBack={onBack}
        onNext={onNext}
        nextDisabled={!slot || selectionLost}
        hint={slot && date && !selectionLost ? `${formatCalendarDate(date, { weekday: "short" })} · ${slot.time}` : undefined}
      />
    </section>
  );
}
