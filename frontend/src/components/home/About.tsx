import { ArrowRight } from "lucide-react";
import { Link } from "react-router";

import { Reveal } from "@/components/common/Reveal";
import { ESTABLISHED_YEAR } from "@/lib/content";
import { responsiveImage } from "@/lib/images";
import { useBarbers, useBusinessSettings, useServices } from "@/lib/queries";

export function About() {
  const { data: barbers } = useBarbers();
  const { data: services } = useServices();
  const { data: business } = useBusinessSettings();
  const maxYears = barbers?.length ? Math.max(...barbers.map((barber) => barber.years_experience)) : null;

  const stats = [
    { value: maxYears ? `${maxYears}+` : "—", label: "Years behind the chair" },
    { value: barbers ? String(barbers.length) : "—", label: "Dedicated barbers" },
    { value: services ? String(services.length) : "—", label: "Signature services" },
  ];

  return (
    <section id="about" aria-labelledby="about-title" className="py-24 sm:py-32">
      <div className="container-page grid items-center gap-16 lg:grid-cols-12">
        <Reveal className="relative lg:col-span-6">
          <div className="absolute -top-4 -left-4 hidden h-full w-full border border-gold/40 sm:block" aria-hidden="true" />
          <img
            {...responsiveImage("interior", "(min-width: 1024px) 45vw, 100vw")}
            alt="The Trimora barbershop interior with leather chairs and warm lighting"
            loading="lazy"
            decoding="async"
            className="relative aspect-[4/5] w-full object-cover sm:aspect-[5/4] lg:aspect-[4/5]"
          />
          <div className="absolute right-0 bottom-0 bg-gold px-6 py-5 text-ink sm:-right-6 sm:-bottom-6">
            <p className="font-display text-4xl leading-none">Est. {ESTABLISHED_YEAR}</p>
            <p className="mt-1 text-[0.65rem] font-bold tracking-[0.25em] uppercase">{business?.city ?? "Brussels"}</p>
          </div>
        </Reveal>

        <div className="lg:col-span-5 lg:col-start-8">
          <Reveal>
            <p className="eyebrow flex items-center gap-4">
              <span className="hairline" aria-hidden="true" />
              The Trimora standard
            </p>
            <h2 id="about-title" className="display mt-5 text-4xl text-white sm:text-5xl">
              A barbershop built on craft, not conveyor belts.
            </h2>
          </Reveal>
          <Reveal delay={0.1}>
            <p className="mt-6 text-lg leading-relaxed text-silver">
              Every appointment starts with a conversation about your hair, your routine and how you want to feel
              walking out. Then we take the time to get it right: precise clipper work, careful scissor detail and a
              hot-towel finish.
            </p>
            <p className="mt-4 leading-relaxed text-silver">
              No rushing between chairs and no upselling. Just honest advice, a good coffee and a cut that still looks
              sharp three weeks later.
            </p>
          </Reveal>
          <Reveal delay={0.2}>
            <dl className="mt-10 grid grid-cols-3 gap-6 border-t border-white/10 pt-8">
              {stats.map((stat) => (
                <div key={stat.label}>
                  <dd className="font-display text-4xl text-gold sm:text-5xl">{stat.value}</dd>
                  <dt className="mt-2 text-xs leading-snug text-silver">{stat.label}</dt>
                </div>
              ))}
            </dl>
            <Link
              to="/barbers"
              className="group mt-10 inline-flex items-center gap-2 text-sm font-semibold tracking-wide text-gold"
            >
              Meet the barbers
              <ArrowRight className="size-4 transition-transform group-hover:translate-x-1" aria-hidden="true" />
            </Link>
          </Reveal>
        </div>
      </div>
    </section>
  );
}
