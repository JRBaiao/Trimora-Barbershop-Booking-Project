import { CircleAlert, LoaderCircle, RefreshCw } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export function Spinner({ className, label = "Loading" }: { className?: string; label?: string }) {
  return (
    <span role="status" className={cn("inline-flex items-center gap-2", className)}>
      <LoaderCircle className="size-5 animate-spin text-gold" aria-hidden="true" />
      <span className="sr-only">{label}</span>
    </span>
  );
}

export function ErrorState({
  title = "Something went wrong",
  message,
  onRetry,
  className,
}: {
  title?: string;
  message?: string;
  onRetry?: () => void;
  className?: string;
}) {
  return (
    <div role="alert" className={cn("flex flex-col items-center gap-4 rounded-md border border-border px-6 py-12 text-center", className)}>
      <CircleAlert className="size-8 text-destructive" aria-hidden="true" />
      <div>
        <p className="font-display text-2xl">{title}</p>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          {message ?? "We couldn't load this information. Please try again in a moment."}
        </p>
      </div>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          <RefreshCw /> Try again
        </Button>
      )}
    </div>
  );
}

export function EmptyState({ icon, title, children, className }: { icon?: ReactNode; title: string; children?: ReactNode; className?: string }) {
  return (
    <div className={cn("flex flex-col items-center gap-3 rounded-md border border-dashed border-border px-6 py-12 text-center", className)}>
      {icon}
      <p className="font-display text-2xl">{title}</p>
      {children && <div className="max-w-md text-sm text-muted-foreground">{children}</div>}
    </div>
  );
}
