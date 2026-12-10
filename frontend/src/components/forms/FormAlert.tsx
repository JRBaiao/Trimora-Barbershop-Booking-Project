import { CircleAlert } from "lucide-react";
import type { ReactNode } from "react";

/** A problem with the whole form (not one field), announced to screen readers. */
export function FormAlert({ children }: { children: ReactNode }) {
  return (
    <div role="alert" className="flex gap-3 rounded-md border border-destructive/40 bg-destructive/10 p-4 text-sm text-white">
      <CircleAlert className="mt-0.5 size-4 shrink-0 text-destructive" aria-hidden="true" />
      <div>{children}</div>
    </div>
  );
}
