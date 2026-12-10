import logoStacked from "@/assets/brand/trimora-logo-light.webp";
import monogram from "@/assets/brand/trimora-monogram-light.webp";
import wordmark from "@/assets/brand/trimora-wordmark-light.webp";
import { cn } from "@/lib/utils";

// Generated from brand/trimora-logo.png by scripts/build_brand_assets.py.
// These are the cream-and-gold versions, made for the site's dark backgrounds.

/** The TM monogram on its own. Decorative: pair it with visible text or a label. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <img
      src={monogram}
      alt=""
      width={218}
      height={192}
      draggable={false}
      className={cn("h-10 w-auto select-none", className)}
    />
  );
}

/** Horizontal lockup, monogram beside the wordmark: navbar and menus. */
export function Logo({ className, subtitle = false }: { className?: string; subtitle?: boolean }) {
  return (
    <span className={cn("inline-flex items-center gap-3", className)}>
      <LogoMark />
      <span className="flex flex-col items-start">
        <img
          src={wordmark}
          alt="Trimora"
          width={492}
          height={96}
          draggable={false}
          className="h-[1.2rem] w-auto select-none"
        />
        {subtitle && (
          <span className="mt-2 text-[0.6rem] font-medium tracking-[0.36em] text-muted-foreground uppercase">
            Barbershop · Brussels
          </span>
        )}
      </span>
    </span>
  );
}

/** Stacked logo, monogram above the wordmark: roomy places such as the footer. */
export function LogoStacked({ className }: { className?: string }) {
  return (
    <img
      src={logoStacked}
      alt="Trimora"
      width={665}
      height={480}
      loading="lazy"
      decoding="async"
      draggable={false}
      className={cn("h-28 w-auto select-none", className)}
    />
  );
}
