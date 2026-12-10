import { Check } from "lucide-react";

import { cn } from "@/lib/utils";

import { STEPS, type Step } from "./useBookingFlow";

export function Stepper({ current, maxReachable, onSelect }: { current: Step; maxReachable: Step; onSelect: (step: Step) => void }) {
  return (
    <nav aria-label="Booking progress">
      <ol className="grid grid-cols-5 gap-2 sm:gap-3">
        {STEPS.map(({ step, label }) => {
          const done = step < current;
          const active = step === current;
          const reachable = step <= maxReachable && !active;
          return (
            <li key={step}>
              <button
                type="button"
                onClick={() => onSelect(step)}
                disabled={!reachable}
                aria-current={active ? "step" : undefined}
                className={cn(
                  "group flex w-full flex-col gap-3 text-left focus-visible:outline-none disabled:cursor-default",
                  reachable && "cursor-pointer",
                )}
              >
                <span
                  className={cn(
                    "h-0.5 w-full transition-colors duration-500",
                    active || done ? "bg-gold" : "bg-white/12",
                  )}
                  aria-hidden="true"
                />
                <span className="flex items-center gap-2">
                  <span
                    className={cn(
                      "flex size-6 shrink-0 items-center justify-center rounded-full border text-[0.7rem] font-semibold transition-colors",
                      active && "border-gold bg-gold text-ink",
                      done && "border-gold text-gold",
                      !active && !done && "border-white/20 text-silver",
                      "group-focus-visible:ring-2 group-focus-visible:ring-gold group-focus-visible:ring-offset-2 group-focus-visible:ring-offset-ink",
                    )}
                  >
                    {done ? <Check className="size-3.5" strokeWidth={3} aria-hidden="true" /> : step}
                  </span>
                  <span
                    className={cn(
                      "hidden text-xs font-semibold tracking-wide md:inline",
                      active ? "text-white" : done ? "text-silver group-hover:text-gold" : "text-silver/60",
                    )}
                  >
                    {label}
                  </span>
                </span>
                <span className="sr-only">
                  Step {step}: {label}
                  {done ? " (completed)" : ""}
                </span>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
