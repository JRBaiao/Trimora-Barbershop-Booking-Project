import { Link } from "react-router";

import { Button } from "@/components/ui/button";
import { usePageTitle } from "@/lib/hooks";

export function NotFoundPage() {
  usePageTitle("Page not found");
  return (
    <div className="container-page flex min-h-[80svh] flex-col items-start justify-center pt-32 pb-24">
      <p className="eyebrow">Error 404</p>
      <h1 className="display mt-5 text-6xl text-white sm:text-8xl">This page has left the chair.</h1>
      <p className="mt-6 max-w-xl text-lg text-silver">The page you're looking for doesn't exist or has moved.</p>
      <div className="mt-10 flex flex-wrap gap-3">
        <Button asChild size="lg">
          <Link to="/book">Book an appointment</Link>
        </Button>
        <Button asChild size="lg" variant="outline">
          <Link to="/">Back to home</Link>
        </Button>
      </div>
    </div>
  );
}
