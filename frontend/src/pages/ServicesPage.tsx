import { ArrowRight, Clock } from "lucide-react";
import { Link } from "react-router";

import { PageHeader } from "@/components/common/PageHeader";
import { Photo } from "@/components/common/Photo";
import { Reveal } from "@/components/common/Reveal";
import { ErrorState } from "@/components/common/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDuration, formatPrice } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";
import { useServices } from "@/lib/queries";

export function ServicesPage() {
  usePageTitle("Services & prices");
  const { data: services, isPending, isError, refetch } = useServices();

  return (
    <>
      <PageHeader
        eyebrow="Services & prices"
        title="Crafted for the way you wear it."
        description="Every appointment includes a consultation, a hot-towel finish and styling advice. No hidden extras, and you pay at the shop."
        image="tools"
      />

      <section aria-label="Services" className="py-20 sm:py-28">
        <div className="container-page">
          {isPending && (
            <div className="grid gap-8 md:grid-cols-2 lg:grid-cols-3" aria-busy="true" aria-label="Loading services">
              {Array.from({ length: 6 }, (_, index) => (
                <div key={index} className="space-y-4">
                  <Skeleton className="aspect-[4/3] w-full" />
                  <Skeleton className="h-8 w-2/3" />
                  <Skeleton className="h-16 w-full" />
                </div>
              ))}
            </div>
          )}
          {isError && <ErrorState onRetry={() => refetch()} message="We couldn't load our services right now." />}

          {services && (
            <ul className="grid gap-x-8 gap-y-14 md:grid-cols-2 lg:grid-cols-3">
              {services.map((service, index) => (
                <li key={service.id}>
                  <Reveal delay={(index % 3) * 0.08} className="h-full">
                    <article className="group flex h-full flex-col">
                      <div className="relative overflow-hidden">
                        <Photo
                          src={service.image_url}
                          alt={`${service.name} at Trimora`}
                          className="aspect-[4/3]"
                          imgClassName="transition-transform duration-1000 ease-[var(--ease-soft)] group-hover:scale-[1.05]"
                        />
                        {service.is_featured && <Badge variant="solid" className="absolute top-4 left-4">Signature</Badge>}
                      </div>
                      <div className="flex flex-1 flex-col pt-6">
                        <div className="flex items-start justify-between gap-4">
                          <h2 className="display text-3xl text-white">{service.name}</h2>
                          <p className="font-display text-3xl text-gold">{formatPrice(service.price)}</p>
                        </div>
                        <p className="mt-2 flex items-center gap-1.5 text-sm text-silver">
                          <Clock className="size-4 text-gold" aria-hidden="true" />
                          {formatDuration(service.duration_minutes)}
                        </p>
                        <p className="mt-4 flex-1 leading-relaxed text-silver">{service.description}</p>
                        <Button asChild className="mt-6 self-start">
                          <Link to={`/book?service=${service.id}`} aria-label={`Book ${service.name}`}>
                            Book now <ArrowRight />
                          </Link>
                        </Button>
                      </div>
                    </article>
                  </Reveal>
                </li>
              ))}
            </ul>
          )}

          <Reveal>
            <p className="mt-20 border-t border-white/10 pt-8 text-center text-sm text-silver">
              Prices are in euros and include VAT. No online payment is required: you pay at the barbershop after your
              appointment.
            </p>
          </Reveal>
        </div>
      </section>
    </>
  );
}
