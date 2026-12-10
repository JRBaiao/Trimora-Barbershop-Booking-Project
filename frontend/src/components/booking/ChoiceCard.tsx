import { Check } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/** A radio button styled as a selectable card. */
export function ChoiceCard({
  name,
  value,
  checked,
  onChange,
  children,
  className,
  disabled,
}: {
  name: string;
  value: string;
  checked: boolean;
  onChange: () => void;
  children: ReactNode;
  className?: string;
  disabled?: boolean;
}) {
  return (
    <label
      className={cn(
        "group relative flex cursor-pointer border bg-ink-soft p-5 transition-[border-color,background-color,transform] duration-300 active:scale-[0.99] sm:p-6",
        "has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-gold has-[:focus-visible]:ring-offset-2 has-[:focus-visible]:ring-offset-ink",
        checked ? "border-gold bg-gold/[0.06]" : "border-white/10 hover:border-white/30",
        disabled && "pointer-events-none opacity-40",
        className,
      )}
    >
      <input
        type="radio"
        name={name}
        value={value}
        checked={checked}
        onChange={onChange}
        disabled={disabled}
        className="sr-only"
      />
      {children}
      <span
        aria-hidden="true"
        className={cn(
          "absolute top-4 right-4 flex size-6 items-center justify-center rounded-full border transition-colors",
          checked ? "border-gold bg-gold text-ink" : "border-white/20 text-transparent",
        )}
      >
        <Check className="size-3.5" strokeWidth={3} />
      </span>
    </label>
  );
}
