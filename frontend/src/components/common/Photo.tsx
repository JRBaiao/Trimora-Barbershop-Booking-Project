import { Scissors } from "lucide-react";
import { useState } from "react";

import { cn } from "@/lib/utils";

interface PhotoProps {
  src: string | null | undefined;
  alt: string;
  className?: string;
  imgClassName?: string;
  /** Shown when no image is uploaded or it fails to load, e.g. initials. */
  fallbackLabel?: string;
  loading?: "lazy" | "eager";
}

/** Image with an on-brand placeholder when the admin hasn't uploaded a photo. */
export function Photo({ src, alt, className, imgClassName, fallbackLabel, loading = "lazy" }: PhotoProps) {
  const [failed, setFailed] = useState(false);
  const showImage = src && !failed;
  return (
    <div className={cn("relative overflow-hidden bg-ink-soft", className)}>
      {showImage ? (
        <img
          src={src}
          alt={alt}
          loading={loading}
          decoding="async"
          onError={() => setFailed(true)}
          className={cn("h-full w-full object-cover", imgClassName)}
        />
      ) : (
        <div role="img" aria-label={alt} className="flex h-full w-full items-center justify-center bg-[radial-gradient(circle_at_center,#242424,#141414)]">
          {fallbackLabel ? (
            <span className="font-display text-5xl text-gold/70">{fallbackLabel}</span>
          ) : (
            <Scissors className="size-10 text-gold/50" aria-hidden="true" />
          )}
        </div>
      )}
    </div>
  );
}
