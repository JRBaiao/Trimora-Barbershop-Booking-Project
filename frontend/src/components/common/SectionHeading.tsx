import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import { Reveal } from "./Reveal";

interface SectionHeadingProps {
  eyebrow: string;
  title: ReactNode;
  description?: ReactNode;
  align?: "left" | "center";
  className?: string;
  id?: string;
}

export function SectionHeading({ eyebrow, title, description, align = "left", className, id }: SectionHeadingProps) {
  const centered = align === "center";
  return (
    <Reveal className={cn("max-w-2xl", centered && "mx-auto text-center", className)}>
      <p className={cn("eyebrow flex items-center gap-4", centered && "justify-center")}>
        <span className="hairline" aria-hidden="true" />
        {eyebrow}
      </p>
      <h2 id={id} className="display mt-5 text-4xl text-foreground sm:text-5xl lg:text-[3.5rem]">
        {title}
      </h2>
      {description && <p className="mt-5 text-base leading-relaxed text-muted-foreground sm:text-lg">{description}</p>}
    </Reveal>
  );
}
