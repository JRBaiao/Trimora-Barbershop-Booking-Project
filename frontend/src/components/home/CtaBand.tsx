import { ArrowRight } from "lucide-react";
import { Link } from "react-router";

import { Reveal } from "@/components/common/Reveal";
import { Button } from "@/components/ui/button";
import { responsiveImage } from "@/lib/images";

export function CtaBand() {
  return (
    <section aria-labelledby="cta-title" className="relative isolate overflow-hidden py-28 sm:py-40">
      <img
        // Sits under an 80% dark overlay: half the screen's resolution is plenty.
        {...responsiveImage("cta", "50vw")}
        alt=""
        aria-hidden="true"
        loading="lazy"
        decoding="async"
        className="absolute inset-0 -z-20 h-full w-full object-cover"
      />
      <div className="absolute inset-0 -z-10 bg-ink/80" aria-hidden="true" />
      <Reveal className="container-page text-center">
        <p className="eyebrow flex items-center justify-center gap-4">
          <span className="hairline" aria-hidden="true" />
          Ready when you are
          <span className="hairline" aria-hidden="true" />
        </p>
        <h2 id="cta-title" className="display mx-auto mt-6 max-w-3xl text-5xl text-white sm:text-7xl">
          Your chair is waiting.
        </h2>
        <p className="mx-auto mt-6 max-w-xl text-lg text-white/75">
          Choose your service, barber and time. It takes less than a minute, and you pay at the shop.
        </p>
        <Button asChild size="lg" className="mt-10">
          <Link to="/book">
            Book an Appointment <ArrowRight />
          </Link>
        </Button>
      </Reveal>
    </section>
  );
}
