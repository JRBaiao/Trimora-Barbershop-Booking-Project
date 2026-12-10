import { motion } from "motion/react";
import type { ReactNode } from "react";

import { type ImageName, responsiveImage } from "@/lib/images";

interface PageHeaderProps {
  eyebrow: string;
  title: ReactNode;
  description?: ReactNode;
  /** Background photo from public/images. */
  image?: ImageName;
  imagePosition?: string;
  children?: ReactNode;
}

export function PageHeader({ eyebrow, title, description, image, imagePosition = "center", children }: PageHeaderProps) {
  return (
    <header className="relative isolate overflow-hidden border-b border-border pt-36 pb-16 sm:pt-44 sm:pb-24">
      {image && (
        <>
          <img
            // Shown at 35% opacity under a gradient: half resolution is plenty.
            {...responsiveImage(image, "50vw")}
            alt=""
            aria-hidden="true"
            fetchPriority="high"
            className="absolute inset-0 -z-20 h-full w-full object-cover opacity-35"
            style={{ objectPosition: imagePosition }}
          />
          <div className="absolute inset-0 -z-10 bg-gradient-to-b from-ink/80 via-ink/75 to-ink" aria-hidden="true" />
        </>
      )}
      <div className="container-page">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1] }}
          className="max-w-3xl"
        >
          <p className="eyebrow flex items-center gap-4">
            <span className="hairline" aria-hidden="true" />
            {eyebrow}
          </p>
          <h1 className="display mt-6 text-5xl text-white sm:text-6xl lg:text-7xl">{title}</h1>
          {description && <p className="mt-6 max-w-2xl text-lg leading-relaxed text-silver">{description}</p>}
          {children}
        </motion.div>
      </div>
    </header>
  );
}
