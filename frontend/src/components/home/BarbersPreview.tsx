import { ArrowRight } from "lucide-react";
import { Link } from "react-router";

import { Photo } from "@/components/common/Photo";
import { Reveal } from "@/components/common/Reveal";
import { SectionHeading } from "@/components/common/SectionHeading";
import { ErrorState } from "@/components/common/States";
import { Skeleton } from "@/components/ui/skeleton";
import { firstName, initials } from "@/lib/format";
import { useBarbers } from "@/lib/queries";

export function BarbersPreview() {
  const { data: barbers, isPending, isError, refetch } = useBarbers();

  return (
    <section aria-labelledby="team-title" className="py-24 sm:py-32">
      <div className="container-page">
        <SectionHeading
          id="team-title"
          eyebrow="The team"
          title="Barbers who listen first."
          description="Choose the barber who suits your style, or let us match you with whoever is free first."
        />

        <div className="mt-14 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {isPending &&
            Array.from({ length: 4 }, (_, index) => <Skeleton key={index} className="aspect-[4/5] w-full" />)}
          {isError && (
            <ErrorState className="sm:col-span-2 lg:col-span-4" onRetry={() => refetch()} message="We couldn't load our team." />
          )}
          {barbers?.map((barber, index) => (
            <Reveal key={barber.id} delay={index * 0.08}>
              <article className="group">
                <Link to={`/barbers#${barber.slug}`} className="block focus-visible:outline-none" aria-label={`About ${barber.full_name}`}>
                  <div className="relative overflow-hidden">
                    <Photo
                      src={barber.photo_url}
                      alt={`Portrait of ${barber.full_name}`}
                      fallbackLabel={initials(barber.full_name)}
                      className="aspect-[4/5]"
                      imgClassName="grayscale-[35%] transition duration-700 ease-[var(--ease-soft)] group-hover:scale-[1.04] group-hover:grayscale-0"
                    />
                    <div className="absolute inset-x-0 bottom-0 h-1/2 bg-gradient-to-t from-ink/90 to-transparent" aria-hidden="true" />
                    <p className="absolute bottom-4 left-5 text-xs font-semibold tracking-[0.2em] text-gold uppercase">
                      {barber.years_experience} years
                    </p>
                    <span className="absolute inset-0 ring-1 ring-transparent transition group-focus-visible:ring-2 group-focus-visible:ring-gold" />
                  </div>
                </Link>
                <h3 className="display mt-5 text-[1.9rem] text-white">{barber.full_name}</h3>
                <p className="mt-1 text-sm text-silver">{barber.title}</p>
                <Link
                  to={`/book?barber=${barber.id}`}
                  className="mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-gold"
                >
                  Book with {firstName(barber.full_name)}
                  <ArrowRight className="size-4 transition-transform group-hover:translate-x-1" aria-hidden="true" />
                </Link>
              </article>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}
