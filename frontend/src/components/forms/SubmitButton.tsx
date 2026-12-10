import { LoaderCircle } from "lucide-react";
import type { ComponentProps } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/** A form's submit button that shows progress and can't be pressed twice. */
export function SubmitButton({
  pending,
  label,
  pendingLabel,
  className,
  variant,
}: {
  pending: boolean;
  label: string;
  pendingLabel: string;
  className?: string;
  variant?: ComponentProps<typeof Button>["variant"];
}) {
  return (
    <Button type="submit" size="lg" variant={variant} className={cn("w-full", className)} disabled={pending}>
      {pending ? (
        <>
          <LoaderCircle className="animate-spin" aria-hidden="true" /> {pendingLabel}
        </>
      ) : (
        label
      )}
    </Button>
  );
}
