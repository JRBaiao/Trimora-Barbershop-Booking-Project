import { ArrowRight } from "lucide-react";
import { Link } from "react-router";

import { PageHeader } from "@/components/common/PageHeader";
import { Photo } from "@/components/common/Photo";
import { Reveal } from "@/components/common/Reveal";
import { ErrorState } from "@/components/common/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { firstName, initials } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";
import { useBarbers } from "@/lib/queries";
import { cn } from "@/lib/utils";

export function BarbersPage() {
  usePageTitle("Our barbers");
  const { data: barbers, isPending, isError, refetch } = useBarbers();

  return (
    <>
      <PageHeader
        eyebrow="The team"
        title="Meet your barbers."
        description="Specialists in fades, classic scissor work, curls and beards. Pick the one who suits your style, or book whoever is free first."
        image="gallery-craft"
        imagePosition="center 30%"
      />

      <section aria-label="Barbers" className="py-20 sm:py-28">
        <div className="container-page space-y-24 sm:space-y-32">
          {isPending &&
            Array.from({ length: 2 }, (_, index) => (
              <div key={index} className="grid gap-10 md:grid-cols-2">
                <Skeleton className="aspect-[4/5] w-full" />
                <div className="space-y-4">
                  <Skeleton className="h-12 w-2/3" />
                  <Skeleton className="h-32 w-full" />
                </div>
              </div>
            ))}
          {isError && <ErrorState onRetry={() => refetch()} message="We couldn't load our team right now." />}

          {barbers?.map((barber, index) => (
            <article key={barber.id} id={barber.slug} className="grid scroll-mt-28 items-center gap-10 md:grid-cols-12 md:gap-16">
              <Reveal className={cn("md:col-span-5", index % 2 === 1 && "md:order-2 md:col-start-8")}>
                <div className="relative">
                  <div
                    aria-hidden="true"
                    className={cn(
                      "absolute -top-4 hidden h-full w-full border border-gold/30 sm:block",
                      index % 2 === 1 ? "-right-4" : "-left-4",
                    )}
                  />
                  <Photo
                    src={barber.photo_url}
                    alt={`Portrait of ${barber.full_name}`}
                    fallbackLabel={initials(barber.full_name)}
                    className="relative aspect-[4/5]"
                  />
                </div>
              </Reveal>

              <Reveal delay={0.1} className={cn("md:col-span-6", index % 2 === 1 ? "md:order-1 md:col-start-1" : "md:col-start-7")}>
                <p className="eyebrow">{barber.title}</p>
                <h2 className="display mt-4 text-5xl text-white sm:text-6xl">{barber.full_name}</h2>
                <p className="mt-3 text-sm font-semibold tracking-[0.2em] text-silver uppercase">
                  {barber.years_experience} years of experience
                </p>
                <p className="mt-6 text-lg leading-relaxed text-silver">{barber.bio}</p>

                {barber.specialties.length > 0 && (
                  <div className="mt-8">
                    <h3 className="text-xs font-semibold tracking-[0.2em] text-silver uppercase">Specialties</h3>
                    <ul className="mt-3 flex flex-wrap gap-2">
                      {barber.specialties.map((specialty) => (
                        <li key={specialty}>
                          <Badge>{specialty}</Badge>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                <div className="mt-8">
                  <h3 className="text-xs font-semibold tracking-[0.2em] text-silver uppercase">Available services</h3>
                  <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-2 text-white">
                    {barber.services.map((service) => (
                      <li key={service.id} className="flex items-center gap-2">
                        <span className="size-1 rounded-full bg-gold" aria-hidden="true" />
                        {service.name}
                      </li>
                    ))}
                  </ul>
                </div>

                <Button asChild size="lg" className="mt-10">
                  <Link to={`/book?barber=${barber.id}`}>
                    Book with {firstName(barber.full_name)} <ArrowRight />
                  </Link>
                </Button>
              </Reveal>
            </article>
          ))}
        </div>
      </section>
    </>
  );
}
