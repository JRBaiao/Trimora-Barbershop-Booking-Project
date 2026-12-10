import { Star } from "lucide-react";

import { Reveal } from "@/components/common/Reveal";
import { SectionHeading } from "@/components/common/SectionHeading";
import { TESTIMONIALS } from "@/lib/content";

export function Testimonials() {
  return (
    <section aria-labelledby="reviews-title" className="theme-cream py-24 sm:py-32">
      <div className="container-page">
        <SectionHeading id="reviews-title" eyebrow="Kind words" title="What our regulars say." align="center" />
        <ul className="mt-16 grid gap-6 lg:grid-cols-3">
          {TESTIMONIALS.map((testimonial, index) => (
            <li key={testimonial.name}>
              <Reveal delay={index * 0.1} className="h-full">
                <figure className="flex h-full flex-col border border-border bg-card p-8 sm:p-10">
                  <div className="flex gap-1 text-gold" aria-label="Rated 5 out of 5">
                    {Array.from({ length: 5 }, (_, star) => (
                      <Star key={star} className="size-4 fill-current" aria-hidden="true" />
                    ))}
                  </div>
                  <blockquote className="mt-6 flex-1 font-display text-2xl leading-snug text-foreground italic">
                    “{testimonial.quote}”
                  </blockquote>
                  <figcaption className="mt-8 border-t border-border pt-6 text-sm">
                    <span className="font-semibold text-foreground">{testimonial.name}</span>
                    <span className="text-muted-foreground"> · {testimonial.detail}</span>
                  </figcaption>
                </figure>
              </Reveal>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
