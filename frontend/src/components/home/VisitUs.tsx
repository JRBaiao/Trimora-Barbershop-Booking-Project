import { Mail, MapPin, Navigation, Phone } from "lucide-react";

import { Reveal } from "@/components/common/Reveal";
import { SectionHeading } from "@/components/common/SectionHeading";
import { SocialLinks } from "@/components/common/SocialIcons";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { formatNotice, shopWeekdayIndex, telHref } from "@/lib/format";
import { useBusinessSettings } from "@/lib/queries";
import type { BusinessSettings } from "@/lib/types";
import { cn } from "@/lib/utils";

function isOpenNow(business: BusinessSettings, now = new Date()): boolean {
  const today = business.opening_hours[shopWeekdayIndex(business.timezone, now)];
  if (!today || today.is_closed || !today.open_time || !today.close_time) return false;
  const time = new Intl.DateTimeFormat("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
    timeZone: business.timezone,
  }).format(now);
  return time >= today.open_time && time < today.close_time;
}

export function VisitUs() {
  const { data: business, isPending } = useBusinessSettings();
  const todayIndex = business ? shopWeekdayIndex(business.timezone) : -1;
  const open = business ? isOpenNow(business) : false;

  return (
    <section id="visit" aria-labelledby="visit-title" className="py-24 sm:py-32">
      <div className="container-page grid gap-16 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <SectionHeading id="visit-title" eyebrow="Visit us" title="Find your chair in Brussels." />
          {isPending && <Skeleton className="mt-10 h-48 w-full" />}
          {business && (
            <Reveal delay={0.1}>
              <address className="mt-10 space-y-6 not-italic">
                <div className="flex gap-4">
                  <MapPin className="mt-1 size-5 shrink-0 text-gold" aria-hidden="true" />
                  <div>
                    <p className="text-xs font-semibold tracking-[0.2em] text-silver uppercase">Location</p>
                    <p className="mt-1 text-lg text-white">
                      {business.address_line}
                      <br />
                      {business.postal_code} {business.city}, {business.country}
                    </p>
                  </div>
                </div>
                <div className="flex gap-4">
                  <Phone className="mt-1 size-5 shrink-0 text-gold" aria-hidden="true" />
                  <div>
                    <p className="text-xs font-semibold tracking-[0.2em] text-silver uppercase">Phone</p>
                    <a href={telHref(business.phone)} className="mt-1 block text-lg text-white transition-colors hover:text-gold">
                      {business.phone}
                    </a>
                  </div>
                </div>
                <div className="flex gap-4">
                  <Mail className="mt-1 size-5 shrink-0 text-gold" aria-hidden="true" />
                  <div>
                    <p className="text-xs font-semibold tracking-[0.2em] text-silver uppercase">Email</p>
                    <a href={`mailto:${business.email}`} className="mt-1 block text-lg break-all text-white transition-colors hover:text-gold">
                      {business.email}
                    </a>
                  </div>
                </div>
              </address>
              <div className="mt-10 flex flex-wrap items-center gap-4">
                {business.maps_url && (
                  <Button asChild variant="outline">
                    <a href={business.maps_url} target="_blank" rel="noopener noreferrer">
                      <Navigation /> Get directions
                      <span className="sr-only"> (opens in a new tab)</span>
                    </a>
                  </Button>
                )}
                <SocialLinks links={business.social_links} />
              </div>
            </Reveal>
          )}
        </div>

        <Reveal delay={0.15} className="lg:col-span-6 lg:col-start-7">
          <div className="border border-white/10 bg-ink-soft p-8 sm:p-12">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <h3 className="display text-3xl text-white">Opening hours</h3>
              {business && (
                <Badge variant={open ? "solid" : "outline"}>
                  <span className={cn("size-1.5 rounded-full", open ? "bg-ink" : "bg-silver")} aria-hidden="true" />
                  {open ? "Open now" : "Closed now"}
                </Badge>
              )}
            </div>
            {isPending && <Skeleton className="mt-8 h-64 w-full" />}
            {business && (
              <dl className="mt-8 divide-y divide-white/8">
                {business.opening_hours.map((day) => {
                  const isToday = day.day_of_week === todayIndex;
                  return (
                    <div
                      key={day.day_of_week}
                      className={cn("flex items-center justify-between py-4 text-[0.95rem]", isToday && "text-gold")}
                    >
                      <dt className={cn(isToday ? "font-semibold" : "text-silver")}>
                        {day.day_name}
                        {isToday && <span className="sr-only"> (today)</span>}
                      </dt>
                      <dd className={cn("tabular-nums", day.is_closed ? "text-silver/60" : isToday ? "" : "text-white")}>
                        {day.is_closed ? "Closed" : `${day.open_time} – ${day.close_time}`}
                      </dd>
                    </div>
                  );
                })}
              </dl>
            )}
            <p className="mt-8 text-sm leading-relaxed text-silver">
              Online booking closes {formatNotice(business?.min_booking_notice_minutes ?? 60)} before each
              appointment. For last-minute visits, give us a call.
            </p>
          </div>
        </Reveal>
      </div>
    </section>
  );
}
