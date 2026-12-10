import { Reveal } from "@/components/common/Reveal";
import { SectionHeading } from "@/components/common/SectionHeading";
import { GALLERY } from "@/lib/content";
import { responsiveImage } from "@/lib/images";
import { cn } from "@/lib/utils";

export function Gallery() {
  return (
    <section id="gallery" aria-labelledby="gallery-title" className="bg-ink-soft py-24 sm:py-32">
      <div className="container-page">
        <SectionHeading id="gallery-title" eyebrow="Inside Trimora" title="The chair, the craft, the details." />
        <ul className="mt-14 grid auto-rows-[160px] grid-flow-dense grid-cols-2 gap-3 sm:auto-rows-[220px] lg:grid-cols-4 lg:auto-rows-[240px]">
          {GALLERY.map((image, index) => (
            <li key={image.image} className={cn("overflow-hidden", image.tall && "row-span-2")}>
              <Reveal delay={(index % 4) * 0.07} className="h-full w-full">
                <img
                  {...responsiveImage(image.image, "(min-width: 1024px) 25vw, 50vw")}
                  alt={image.alt}
                  loading="lazy"
                  decoding="async"
                  className="h-full w-full object-cover transition-transform duration-1000 ease-[var(--ease-soft)] hover:scale-[1.04]"
                />
              </Reveal>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
