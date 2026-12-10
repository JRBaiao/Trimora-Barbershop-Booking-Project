import { ArrowRight, Clock } from "lucide-react";
import { Link } from "react-router";

import { Reveal } from "@/components/common/Reveal";
import { SectionHeading } from "@/components/common/SectionHeading";
import { ErrorState } from "@/components/common/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDuration, formatPrice } from "@/lib/format";
import { useServices } from "@/lib/queries";

/** Homepage price list: featured services first, every price from the database. */
export function ServiceMenu() {
  const { data: services, isPending, isError, refetch } = useServices();
  const ordered = services ? [...services].sort((a, b) => Number(b.is_featured) - Number(a.is_featured)) : [];

  return (
    <section aria-labelledby="menu-title" className="theme-cream py-24 sm:py-32">
      <div className="container-page">
        <div className="flex flex-col justify-between gap-8 lg:flex-row lg:items-end">
          <SectionHeading
            id="menu-title"
            eyebrow="Services & prices"
            title="The menu"
            description="Every service includes a consultation, a hot-towel finish and styling advice. Prices are all-in; you pay at the shop."
          />
          <Reveal>
            <Button asChild variant="outline">
              <Link to="/services">View all services</Link>
            </Button>
          </Reveal>
        </div>

        <div className="mt-14 border-t border-border">
          {isPending && (
            <ul aria-busy="true" aria-label="Loading services">
              {Array.from({ length: 4 }, (_, index) => (
                <li key={index} className="flex justify-between gap-6 border-b border-border py-8">
                  <div className="flex-1 space-y-3">
                    <Skeleton className="h-8 w-56" />
                    <Skeleton className="h-4 w-full max-w-lg" />
                  </div>
                  <Skeleton className="h-8 w-16" />
                </li>
              ))}
            </ul>
          )}
          {isError && <ErrorState className="mt-8" onRetry={() => refetch()} message="We couldn't load our services." />}
          {services && (
            <ul>
              {ordered.map((service, index) => (
                <li key={service.id}>
                  <Reveal delay={Math.min(index * 0.06, 0.3)} y={16}>
                    <div className="group grid gap-x-10 gap-y-4 border-b border-border py-8 sm:grid-cols-[1fr_auto]">
                      <div>
                        <div className="flex flex-wrap items-center gap-3">
                          <h3 className="display text-3xl text-foreground sm:text-[2.1rem]">{service.name}</h3>
                          {service.is_featured && <Badge>Signature</Badge>}
                        </div>
                        <p className="mt-3 max-w-2xl leading-relaxed text-muted-foreground">{service.description}</p>
                      </div>
                      <div className="flex items-center justify-between gap-6 sm:flex-col sm:items-end sm:justify-start">
                        <p className="font-display text-4xl leading-none text-foreground">{formatPrice(service.price)}</p>
                        <p className="flex items-center gap-1.5 text-sm text-muted-foreground">
                          <Clock className="size-4" aria-hidden="true" />
                          {formatDuration(service.duration_minutes)}
                        </p>
                        <Link
                          to={`/book?service=${service.id}`}
                          className="inline-flex items-center gap-1.5 text-sm font-semibold text-accent-text"
                          aria-label={`Book ${service.name}`}
                        >
                          Book
                          <ArrowRight className="size-4 transition-transform group-hover:translate-x-1" aria-hidden="true" />
                        </Link>
                      </div>
                    </div>
                  </Reveal>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </section>
  );
}
