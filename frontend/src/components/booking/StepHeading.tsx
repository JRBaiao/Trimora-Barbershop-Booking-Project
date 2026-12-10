import type { ReactNode, Ref } from "react";

export function StepHeading({
  step,
  title,
  children,
  ref,
}: {
  step: number;
  title: string;
  children?: ReactNode;
  ref?: Ref<HTMLHeadingElement>;
}) {
  return (
    <div className="mb-8">
      <p className="eyebrow">Step {step} of 5</p>
      <h2 ref={ref} tabIndex={-1} className="display mt-3 text-4xl text-white focus:outline-none sm:text-5xl">
        {title}
      </h2>
      {children && <p className="mt-3 text-silver">{children}</p>}
    </div>
  );
}
