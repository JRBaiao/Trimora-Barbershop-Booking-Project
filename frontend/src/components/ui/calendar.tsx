import { ChevronLeft, ChevronRight } from "lucide-react";
import * as React from "react";
import { DayPicker } from "react-day-picker";

import { cn } from "@/lib/utils";

/** react-day-picker v9 styled for Trimora (shadcn/ui calendar pattern). */
function Calendar({ className, classNames, showOutsideDays = false, ...props }: React.ComponentProps<typeof DayPicker>) {
  return (
    <DayPicker
      showOutsideDays={showOutsideDays}
      weekStartsOn={1}
      className={cn("relative w-fit select-none", className)}
      classNames={{
        months: "relative flex flex-col gap-6 sm:flex-row",
        month: "flex w-full flex-col gap-4",
        nav: "absolute inset-x-0 top-0 flex items-center justify-between",
        button_previous:
          "inline-flex size-10 items-center justify-center rounded-md border border-border text-foreground transition-colors hover:border-gold hover:text-gold disabled:pointer-events-none disabled:opacity-30",
        button_next:
          "inline-flex size-10 items-center justify-center rounded-md border border-border text-foreground transition-colors hover:border-gold hover:text-gold disabled:pointer-events-none disabled:opacity-30",
        month_caption: "flex h-10 items-center justify-center",
        caption_label: "font-display text-2xl text-foreground",
        month_grid: "w-full border-collapse",
        weekdays: "flex",
        weekday: "w-11 pb-2 text-center text-[0.7rem] font-semibold uppercase tracking-[0.15em] text-muted-foreground sm:w-12",
        week: "mt-1 flex w-full",
        day: "relative size-11 p-0 text-center sm:size-12",
        day_button:
          "inline-flex size-11 items-center justify-center rounded-md text-[0.95rem] font-medium transition-colors hover:bg-foreground/8 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring sm:size-12",
        selected: "[&>button]:bg-gold [&>button]:text-ink [&>button]:hover:bg-gold-light [&>button]:hover:text-ink",
        today: "[&>button]:ring-1 [&>button]:ring-inset [&>button]:ring-gold/60",
        outside: "text-muted-foreground/40",
        disabled: "[&>button]:pointer-events-none [&>button]:text-foreground/20 [&>button]:line-through [&>button]:decoration-foreground/20",
        hidden: "invisible",
        ...classNames,
      }}
      components={{
        Chevron: ({ orientation, className: chevronClass }) =>
          orientation === "left" ? (
            <ChevronLeft className={cn("size-5", chevronClass)} aria-hidden="true" />
          ) : (
            <ChevronRight className={cn("size-5", chevronClass)} aria-hidden="true" />
          ),
      }}
      {...props}
    />
  );
}

export { Calendar };
