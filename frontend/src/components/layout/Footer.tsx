import { Mail, MapPin, Phone } from "lucide-react";
import { Link } from "react-router";

import { LogoStacked } from "@/components/common/Logo";
import { SocialLinks } from "@/components/common/SocialIcons";
import { NAV_LINKS, STAFF_LOGIN_URL } from "@/lib/content";
import { telHref } from "@/lib/format";
import { useBusinessSettings } from "@/lib/queries";

export function Footer() {
  const { data: business } = useBusinessSettings();
  const year = new Date().getFullYear();

  return (
    <footer className="border-t border-white/8 bg-ink">
      <div className="container-page grid gap-12 py-16 sm:grid-cols-2 lg:grid-cols-12 lg:py-20">
        <div className="lg:col-span-4">
          <LogoStacked />
          <p className="mt-8 max-w-xs text-sm leading-relaxed text-silver">
            {business?.tagline ?? "Precision grooming in the heart of Brussels"}. Book online in a minute and pay at
            the shop.
          </p>
          {business && <SocialLinks links={business.social_links} className="mt-6" />}
        </div>

        <nav aria-label="Footer" className="lg:col-span-2">
          <p className="eyebrow">Explore</p>
          <ul className="mt-5 space-y-3 text-sm">
            {[...NAV_LINKS, { label: "Book online", to: "/book" }, { label: "My account", to: "/account" }].map((link) => (
              <li key={link.to}>
                <Link to={link.to} className="text-silver transition-colors hover:text-gold">
                  {link.label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>

        <div className="lg:col-span-3">
          <p className="eyebrow">Contact</p>
          {business ? (
            <ul className="mt-5 space-y-4 text-sm text-silver">
              <li className="flex gap-3">
                <MapPin className="mt-0.5 size-4 shrink-0 text-gold" aria-hidden="true" />
                <span>
                  {business.address_line}
                  <br />
                  {business.postal_code} {business.city}
                </span>
              </li>
              <li>
                <a href={telHref(business.phone)} className="flex gap-3 transition-colors hover:text-gold">
                  <Phone className="mt-0.5 size-4 shrink-0 text-gold" aria-hidden="true" />
                  {business.phone}
                </a>
              </li>
              <li>
                <a href={`mailto:${business.email}`} className="flex gap-3 break-all transition-colors hover:text-gold">
                  <Mail className="mt-0.5 size-4 shrink-0 text-gold" aria-hidden="true" />
                  {business.email}
                </a>
              </li>
            </ul>
          ) : (
            <p className="mt-5 text-sm text-silver">Brussels, Belgium</p>
          )}
        </div>

        <div className="lg:col-span-3">
          <p className="eyebrow">Opening hours</p>
          {business && (
            <dl className="mt-5 space-y-2 text-sm">
              {business.opening_hours.map((day) => (
                <div key={day.day_of_week} className="flex justify-between gap-4">
                  <dt className="text-silver">{day.day_name}</dt>
                  <dd className={day.is_closed ? "text-silver/60" : "text-white"}>
                    {day.is_closed ? "Closed" : `${day.open_time} – ${day.close_time}`}
                  </dd>
                </div>
              ))}
            </dl>
          )}
        </div>
      </div>

      <div className="border-t border-white/8">
        <div className="container-page flex flex-col gap-4 py-6 text-xs text-silver/80 sm:flex-row sm:items-center sm:justify-between">
          <p>
            © {year} {business?.name ?? "Trimora"}. No online payment: you pay at the barbershop.
          </p>
          <ul className="flex flex-wrap gap-x-6 gap-y-2">
            <li>
              <Link to="/privacy" className="transition-colors hover:text-gold">
                Privacy notice
              </Link>
            </li>
            <li>
              <Link to="/booking-policy" className="transition-colors hover:text-gold">
                Booking policy
              </Link>
            </li>
            {STAFF_LOGIN_URL && (
              <li>
                {/* The Django admin: a full page load, not a route of this site. */}
                <a href={STAFF_LOGIN_URL} className="transition-colors hover:text-gold">
                  Staff login
                </a>
              </li>
            )}
          </ul>
        </div>
      </div>
    </footer>
  );
}
