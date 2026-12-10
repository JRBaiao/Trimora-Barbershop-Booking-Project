import { Users } from "lucide-react";
import type { Ref } from "react";

import { Photo } from "@/components/common/Photo";
import { ErrorState } from "@/components/common/States";
import { Skeleton } from "@/components/ui/skeleton";
import { initials } from "@/lib/format";
import type { Barber } from "@/lib/types";

import { ChoiceCard } from "./ChoiceCard";
import { StepHeading } from "./StepHeading";
import { StepNav } from "./StepNav";
import type { BarberChoice } from "./useBookingFlow";

interface StepBarberProps {
  barbers: Barber[] | undefined;
  isPending: boolean;
  isError: boolean;
  onRetry: () => void;
  selected: BarberChoice;
  onSelect: (choice: BarberChoice) => void;
  onNext: () => void;
  onBack: () => void;
  serviceName?: string;
  headingRef?: Ref<HTMLHeadingElement>;
}

export function StepBarber({
  barbers,
  isPending,
  isError,
  onRetry,
  selected,
  onSelect,
  onNext,
  onBack,
  serviceName,
  headingRef,
}: StepBarberProps) {
  return (
    <section>
      <StepHeading ref={headingRef} step={2} title="Choose your barber">
        {serviceName ? `Everyone below offers ${serviceName}.` : null}
      </StepHeading>

      {isPending && (
        <div className="grid gap-4 sm:grid-cols-2" aria-busy="true">
          {Array.from({ length: 4 }, (_, index) => (
            <Skeleton key={index} className="h-28" />
          ))}
        </div>
      )}
      {isError && <ErrorState onRetry={onRetry} message="We couldn't load the team." />}

      {barbers && (
        <fieldset>
          <legend className="sr-only">Barbers</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            <ChoiceCard name="barber" value="any" checked={selected === "any"} onChange={() => onSelect("any")}>
              <div className="flex items-center gap-4 pr-8">
                <span className="flex size-16 shrink-0 items-center justify-center border border-gold/40 bg-gold/10 text-gold">
                  <Users className="size-7" aria-hidden="true" />
                </span>
                <span>
                  <span className="block font-display text-2xl text-white">Any available barber</span>
                  <span className="mt-1 block text-sm text-silver">See every free time across the team</span>
                </span>
              </div>
            </ChoiceCard>

            {barbers.map((barber) => (
              <ChoiceCard
                key={barber.id}
                name="barber"
                value={String(barber.id)}
                checked={selected === barber.id}
                onChange={() => onSelect(barber.id)}
              >
                <div className="flex items-center gap-4 pr-8">
                  <Photo
                    src={barber.photo_url}
                    alt=""
                    fallbackLabel={initials(barber.full_name)}
                    className="size-16 shrink-0 [&_span]:text-2xl"
                  />
                  <span className="min-w-0">
                    <span className="block font-display text-2xl text-white">{barber.full_name}</span>
                    <span className="mt-1 block text-sm text-silver">
                      {barber.title} · {barber.years_experience} yrs
                    </span>
                    {barber.specialties.length > 0 && (
                      <span className="mt-1 block truncate text-xs text-gold/80">{barber.specialties.join(" · ")}</span>
                    )}
                  </span>
                </div>
              </ChoiceCard>
            ))}
          </div>
          {barbers.length === 0 && (
            <p className="mt-6 text-sm text-silver">
              No barber currently offers this service online. Please choose another service or call us.
            </p>
          )}
        </fieldset>
      )}

      <StepNav onBack={onBack} onNext={onNext} nextDisabled={selected === null} />
    </section>
  );
}
