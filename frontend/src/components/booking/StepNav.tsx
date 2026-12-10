import { ArrowLeft, ArrowRight } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";

export function StepNav({
  onBack,
  onNext,
  nextLabel = "Continue",
  nextDisabled,
  nextType = "button",
  hint,
}: {
  onBack?: () => void;
  onNext?: () => void;
  nextLabel?: ReactNode;
  nextDisabled?: boolean;
  nextType?: "button" | "submit";
  hint?: ReactNode;
}) {
  return (
    <div className="mt-10 flex flex-col-reverse gap-4 border-t border-white/10 pt-8 sm:flex-row sm:items-center sm:justify-between">
      {onBack ? (
        <Button type="button" variant="ghost" onClick={onBack} className="self-start px-0 hover:bg-transparent">
          <ArrowLeft /> Back
        </Button>
      ) : (
        <span />
      )}
      <div className="flex flex-col items-stretch gap-3 sm:flex-row sm:items-center">
        {hint && <p className="text-sm text-silver">{hint}</p>}
        <Button type={nextType} size="lg" onClick={onNext} disabled={nextDisabled}>
          {nextLabel} <ArrowRight />
        </Button>
      </div>
    </div>
  );
}
