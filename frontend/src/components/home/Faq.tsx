import { Link } from "react-router";

import { Reveal } from "@/components/common/Reveal";
import { SectionHeading } from "@/components/common/SectionHeading";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { faqItems } from "@/lib/content";
import { useBusinessSettings } from "@/lib/queries";

export function Faq() {
  const { data: business } = useBusinessSettings();
  const items = faqItems(business?.cancellation_notice_hours ?? 24);

  return (
    <section id="faq" aria-labelledby="faq-title" className="bg-ink-soft py-24 sm:py-32">
      <div className="container-page grid gap-12 lg:grid-cols-12">
        <div className="lg:col-span-4">
          <div className="lg:sticky lg:top-32">
            <SectionHeading id="faq-title" eyebrow="Good to know" title="Questions, answered." />
            <Reveal delay={0.1}>
              <p className="mt-6 text-silver">
                Anything else? Read our{" "}
                <Link to="/booking-policy" className="text-gold underline-offset-4 hover:underline">
                  booking policy
                </Link>{" "}
                or get in touch, we're happy to help.
              </p>
            </Reveal>
          </div>
        </div>
        <Reveal delay={0.1} className="lg:col-span-7 lg:col-start-6">
          <Accordion type="single" collapsible className="border-t border-border">
            {items.map((item) => (
              <AccordionItem key={item.question} value={item.question}>
                <AccordionTrigger>{item.question}</AccordionTrigger>
                <AccordionContent>{item.answer}</AccordionContent>
              </AccordionItem>
            ))}
          </Accordion>
        </Reveal>
      </div>
    </section>
  );
}
