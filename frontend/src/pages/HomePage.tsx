import { About } from "@/components/home/About";
import { BarbersPreview } from "@/components/home/BarbersPreview";
import { CtaBand } from "@/components/home/CtaBand";
import { Faq } from "@/components/home/Faq";
import { Gallery } from "@/components/home/Gallery";
import { Hero } from "@/components/home/Hero";
import { ServiceMenu } from "@/components/home/ServiceMenu";
import { Testimonials } from "@/components/home/Testimonials";
import { VisitUs } from "@/components/home/VisitUs";
import { usePageTitle } from "@/lib/hooks";

export function HomePage() {
  usePageTitle("");
  return (
    <>
      <Hero />
      <About />
      <ServiceMenu />
      <BarbersPreview />
      <Gallery />
      <Testimonials />
      <VisitUs />
      <Faq />
      <CtaBand />
    </>
  );
}
