import { ArrowRight, Clock, MapPin } from "lucide-react";
import { motion } from "motion/react";
import { Link } from "react-router";

import { Button } from "@/components/ui/button";
import { shopWeekdayIndex } from "@/lib/format";
import { useBusinessSettings } from "@/lib/queries";
import { cn } from "@/lib/utils";

const ease = [0.22, 1, 0.36, 1] as const;
const container = { hidden: {}, show: { transition: { staggerChildren: 0.12, delayChildren: 0.2 } } };
const item = { hidden: { opacity: 0, y: 28 }, show: { opacity: 1, y: 0, transition: { duration: 0.9, ease } } };

export function Hero() {
  const { data: business } = useBusinessSettings();
  const today = business ? business.opening_hours[shopWeekdayIndex(business.timezone)] : undefined;

  return (
    <section aria-labelledby="hero-title" className="relative isolate flex min-h-svh items-end overflow-hidden pt-32 pb-16 sm:items-center sm:pb-24">
      <motion.img
        src="/images/hero.webp"
        alt=""
        aria-hidden="true"
        fetchPriority="high"
        initial={{ scale: 1.08 }}
        animate={{ scale: 1 }}
        transition={{ duration: 2.6, ease }}
        className="absolute inset-0 -z-20 h-full w-full object-cover object-[70%_center]"
      />
      <div className="absolute inset-0 -z-10 bg-ink/40" aria-hidden="true" />
      <div className="absolute inset-0 -z-10 bg-gradient-to-r from-ink via-ink/75 to-ink/0 sm:via-ink/60" aria-hidden="true" />
      <div className="absolute inset-x-0 bottom-0 -z-10 h-40 bg-gradient-to-t from-ink to-transparent" aria-hidden="true" />

      <div className="container-page">
        <motion.div variants={container} initial="hidden" animate="show" className="max-w-2xl">
          <motion.p variants={item} className="eyebrow flex items-center gap-4">
            <span className="hairline" aria-hidden="true" />
            Barbershop · Brussels
          </motion.p>
          <motion.h1 variants={item} id="hero-title" className="display mt-7 text-[3.4rem] text-white sm:text-7xl lg:text-[5.75rem]">
            Sharp cuts.
            <br />
            <span className="font-normal text-gold italic">Quiet</span> confidence.
          </motion.h1>
          <motion.p variants={item} className="mt-7 max-w-lg text-lg leading-relaxed text-white/75">
            Classic craft and modern technique from barbers who take their time. Reserve your chair online in under a
            minute and pay at the shop.
          </motion.p>
          <motion.div variants={item} className="mt-10 flex flex-col gap-3 sm:flex-row">
            <Button asChild size="lg">
              <Link to="/book">
                Book an Appointment <ArrowRight />
              </Link>
            </Button>
            <Button asChild size="lg" variant="outline" className="border-white/30 text-white">
              <Link to="/services">Services &amp; prices</Link>
            </Button>
          </motion.div>

          {/* Always rendered (hidden until loaded) so the hero keeps its height. */}
          <motion.dl
            variants={item}
            className={cn("mt-14 flex flex-col gap-4 text-sm text-white/70 sm:flex-row sm:gap-10", !business && "invisible")}
          >
              <div className="flex items-center gap-3">
                <Clock className="size-4 text-gold" aria-hidden="true" />
                <dt className="sr-only">Today</dt>
                <dd>
                  {today && !today.is_closed ? (
                    <>
                      Open today <span className="text-white">{today.open_time} – {today.close_time}</span>
                    </>
                  ) : (
                    "Closed today. Book ahead for tomorrow"
                  )}
                </dd>
              </div>
              <div className="flex items-center gap-3">
                <MapPin className="size-4 text-gold" aria-hidden="true" />
                <dt className="sr-only">Address</dt>
                <dd>{business ? `${business.address_line}, ${business.city}` : "Loading address"}</dd>
              </div>
            </motion.dl>
        </motion.div>
      </div>

      <motion.div
        aria-hidden="true"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 1.6, duration: 1 }}
        className="absolute bottom-8 left-1/2 hidden -translate-x-1/2 flex-col items-center gap-3 text-[0.65rem] tracking-[0.3em] text-white/50 uppercase md:flex"
      >
        Scroll
        <span className="relative h-12 w-px overflow-hidden bg-white/15">
          <motion.span
            className="absolute inset-x-0 top-0 h-1/2 bg-gold"
            animate={{ y: ["-100%", "200%"] }}
            transition={{ duration: 2.2, repeat: Infinity, ease: "easeInOut" }}
          />
        </span>
      </motion.div>
    </section>
  );
}
