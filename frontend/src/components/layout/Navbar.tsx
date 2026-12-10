import { Menu, Phone, UserRound } from "lucide-react";
import { Link, NavLink, useLocation } from "react-router";

import { Logo } from "@/components/common/Logo";
import { Button } from "@/components/ui/button";
import { Sheet, SheetClose, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { NAV_LINKS } from "@/lib/content";
import { telHref } from "@/lib/format";
import { useScrolled } from "@/lib/hooks";
import { useBusinessSettings, useCustomer } from "@/lib/queries";
import { cn } from "@/lib/utils";

function navLinkClass({ isActive }: { isActive: boolean }) {
  return cn(
    "relative py-2 text-[0.8rem] font-semibold tracking-[0.18em] uppercase transition-colors hover:text-gold",
    "after:absolute after:inset-x-0 after:-bottom-0.5 after:h-px after:origin-left after:scale-x-0 after:bg-gold after:transition-transform after:duration-300 hover:after:scale-x-100",
    isActive ? "text-gold after:scale-x-100" : "text-white/85",
  );
}

export function Navbar() {
  const { pathname } = useLocation();
  const scrolled = useScrolled();
  const { data: business } = useBusinessSettings();
  const customer = useCustomer();
  const account = customer
    ? { to: "/account", label: "My account" }
    : { to: "/account/login", label: "Log in" };
  const overHero = pathname === "/" && !scrolled;

  return (
    <header
      className={cn(
        "fixed inset-x-0 top-0 z-40 transition-[background-color,border-color,padding] duration-500",
        overHero
          ? "border-b border-transparent bg-transparent py-6"
          : "border-b border-white/8 bg-ink/95 py-3.5 md:bg-ink/90 md:backdrop-blur-md md:supports-[backdrop-filter]:bg-ink/75",
      )}
    >
      <nav aria-label="Main" className="container-page flex items-center justify-between gap-6">
        <Link to="/" aria-label="Trimora, home" className="rounded-sm">
          <Logo />
        </Link>

        <ul className="hidden items-center gap-9 lg:flex">
          {NAV_LINKS.map((link) => (
            <li key={link.to}>
              {link.to.includes("#") ? (
                <Link to={link.to} className={navLinkClass({ isActive: false })}>
                  {link.label}
                </Link>
              ) : (
                <NavLink to={link.to} className={navLinkClass}>
                  {link.label}
                </NavLink>
              )}
            </li>
          ))}
        </ul>

        <div className="flex items-center gap-3">
          {business?.phone && (
            <a
              href={telHref(business.phone)}
              className="hidden items-center gap-2 text-sm text-white/80 transition-colors hover:text-gold xl:inline-flex"
            >
              <Phone className="size-4 text-gold" aria-hidden="true" />
              {business.phone}
            </a>
          )}
          <NavLink
            to={account.to}
            className={({ isActive }) =>
              cn(
                "hidden items-center gap-2 py-2 text-[0.8rem] font-semibold tracking-[0.18em] uppercase transition-colors hover:text-gold sm:inline-flex",
                isActive ? "text-gold" : "text-white/85",
              )
            }
          >
            <UserRound className="size-4 text-gold" aria-hidden="true" />
            {account.label}
          </NavLink>
          <Button asChild size="sm" className="hidden sm:inline-flex">
            <Link to="/book">Book now</Link>
          </Button>

          <Sheet>
            <SheetTrigger asChild>
              <Button variant="ghost" size="icon" className="text-white lg:hidden" aria-label="Open menu">
                <Menu className="size-6!" />
              </Button>
            </SheetTrigger>
            <SheetContent>
              <SheetTitle className="sr-only">Menu</SheetTitle>
              <SheetDescription className="sr-only">Site navigation</SheetDescription>
              <Logo subtitle />
              <ul className="mt-14 flex flex-col gap-1">
                {[{ label: "Home", to: "/" }, ...NAV_LINKS].map((link) => (
                  <li key={link.to}>
                    <SheetClose asChild>
                      <Link
                        to={link.to}
                        className="block border-b border-white/8 py-4 font-display text-3xl text-white transition-colors hover:text-gold"
                      >
                        {link.label}
                      </Link>
                    </SheetClose>
                  </li>
                ))}
              </ul>
              <div className="mt-auto flex flex-col gap-4 pt-10">
                <SheetClose asChild>
                  <Button asChild size="lg">
                    <Link to="/book">Book an appointment</Link>
                  </Button>
                </SheetClose>
                <SheetClose asChild>
                  <Button asChild size="lg" variant="outline">
                    <Link to={account.to}>
                      <UserRound aria-hidden="true" /> {account.label}
                    </Link>
                  </Button>
                </SheetClose>
                {business?.phone && (
                  <a href={telHref(business.phone)} className="inline-flex items-center justify-center gap-2 text-sm text-silver">
                    <Phone className="size-4 text-gold" aria-hidden="true" /> {business.phone}
                  </a>
                )}
              </div>
            </SheetContent>
          </Sheet>
        </div>
      </nav>
    </header>
  );
}
