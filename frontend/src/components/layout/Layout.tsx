import { AnimatePresence, motion } from "motion/react";
import { Suspense } from "react";
import { useLocation, useOutlet } from "react-router";

import { Spinner } from "@/components/common/States";
import { Toaster } from "@/components/ui/sonner";

import { Footer } from "./Footer";
import { Navbar } from "./Navbar";
import { ScrollManager } from "./ScrollManager";

export function Layout() {
  const location = useLocation();
  // Capture the matched route element so the exiting page keeps rendering
  // its own content during the transition.
  const outlet = useOutlet();

  return (
    <div className="flex min-h-svh flex-col">
      <a
        href="#main"
        className="sr-only z-50 rounded-md bg-gold px-4 py-2 font-semibold text-ink focus:not-sr-only focus:fixed focus:top-4 focus:left-4"
      >
        Skip to content
      </a>
      <ScrollManager />
      <Navbar />
      <AnimatePresence mode="wait" initial={false}>
        <motion.main
          id="main"
          key={location.pathname}
          tabIndex={-1}
          className="flex-1 focus:outline-none"
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0, transition: { duration: 0.4, ease: [0.22, 1, 0.36, 1] } }}
          exit={{ opacity: 0, transition: { duration: 0.2 } }}
        >
          <Suspense fallback={<PageLoader />}>{outlet}</Suspense>
        </motion.main>
      </AnimatePresence>
      <Footer />
      <Toaster />
    </div>
  );
}

function PageLoader() {
  return (
    <div className="flex min-h-svh items-center justify-center pt-20">
      <Spinner label="Loading page" />
    </div>
  );
}
