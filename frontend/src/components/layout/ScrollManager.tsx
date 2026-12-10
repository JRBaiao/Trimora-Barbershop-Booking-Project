import { useEffect, useRef } from "react";
import { useLocation } from "react-router";

const PAGE_TRANSITION_MS = 260;

/** Scroll to the top on page changes, or to `#section` targets once rendered. */
export function ScrollManager() {
  const { pathname, hash, key } = useLocation();
  const previousPath = useRef(pathname);

  useEffect(() => {
    const samePage = previousPath.current === pathname;
    previousPath.current = pathname;

    const timer = window.setTimeout(
      () => {
        if (hash) {
          const target = document.getElementById(decodeURIComponent(hash.slice(1)));
          if (target) {
            target.scrollIntoView({ behavior: samePage ? "smooth" : "auto", block: "start" });
            return;
          }
        }
        if (!samePage) window.scrollTo({ top: 0, left: 0, behavior: "instant" as ScrollBehavior });
      },
      samePage ? 0 : PAGE_TRANSITION_MS,
    );
    return () => window.clearTimeout(timer);
  }, [pathname, hash, key]);

  return null;
}
