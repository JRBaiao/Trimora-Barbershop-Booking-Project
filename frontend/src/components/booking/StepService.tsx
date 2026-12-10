import { Clock } from "lucide-react";
import type { Ref } from "react";

import { ErrorState } from "@/components/common/States";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDuration, formatPrice } from "@/lib/format";
import type { Service } from "@/lib/types";

import { ChoiceCard } from "./ChoiceCard";
import { StepHeading } from "./StepHeading";
import { StepNav } from "./StepNav";

interface StepServiceProps {
  services: Service[] | undefined;
  isPending: boolean;
  isError: boolean;
  onRetry: () => void;
  selectedId: number | null;
  onSelect: (id: number) => void;
  onNext: () => void;
  /** When a barber was preselected: the services they offer. */
  restrictTo?: number[] | null;
  barberName?: string;
  headingRef?: Ref<HTMLHeadingElement>;
}

export function StepService({
  services,
  isPending,
  isError,
  onRetry,
  selectedId,
  onSelect,
  onNext,
  restrictTo,
  barberName,
  headingRef,
}: StepServiceProps) {
  const visible = services?.filter((service) => !restrictTo || restrictTo.includes(service.id));

  return (
    <section>
      <StepHeading ref={headingRef} step={1} title="Choose your service">
        {barberName ? `Services offered by ${barberName}.` : "Prices include everything. You pay at the barbershop."}
      </StepHeading>

      {isPending && (
        <div className="grid gap-4 sm:grid-cols-2" aria-busy="true">
          {Array.from({ length: 4 }, (_, index) => (
            <Skeleton key={index} className="h-36" />
          ))}
        </div>
      )}
      {isError && <ErrorState onRetry={onRetry} message="We couldn't load our services." />}

      {visible && (
        <fieldset>
          <legend className="sr-only">Services</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            {visible.map((service) => (
              <ChoiceCard
                key={service.id}
                name="service"
                value={String(service.id)}
                checked={selectedId === service.id}
                onChange={() => onSelect(service.id)}
              >
                <div className="flex w-full flex-col pr-8">
                  <div className="flex items-center gap-2">
                    <span className="font-display text-2xl text-white">{service.name}</span>
                    {service.is_featured && <Badge className="hidden sm:inline-flex">Signature</Badge>}
                  </div>
                  <span className="mt-2 line-clamp-2 text-sm leading-relaxed text-silver">{service.description}</span>
                  <span className="mt-4 flex items-center justify-between border-t border-white/8 pt-4">
                    <span className="flex items-center gap-1.5 text-sm text-silver">
                      <Clock className="size-4 text-gold" aria-hidden="true" />
                      {formatDuration(service.duration_minutes)}
                    </span>
                    <span className="font-display text-2xl text-gold">{formatPrice(service.price)}</span>
                  </span>
                </div>
              </ChoiceCard>
            ))}
          </div>
        </fieldset>
      )}

      <StepNav onNext={onNext} nextDisabled={!selectedId} />
    </section>
  );
}
