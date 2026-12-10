import type { ReactNode } from "react";
import { Link } from "react-router";

import { PageHeader } from "@/components/common/PageHeader";
import { formatNotice } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";
import { useBusinessSettings } from "@/lib/queries";

function Prose({ children }: { children: ReactNode }) {
  return (
    <div className="container-page max-w-3xl py-16 sm:py-24">
      <div className="space-y-10 leading-relaxed text-silver [&_a]:text-gold [&_a]:underline [&_a]:underline-offset-4 [&_h2]:font-display [&_h2]:text-3xl [&_h2]:text-white [&_li]:ml-5 [&_li]:list-disc [&_section]:space-y-4 [&_strong]:text-white [&_ul]:space-y-2">
        {children}
      </div>
    </div>
  );
}

export function PrivacyPage() {
  usePageTitle("Privacy notice");
  const { data: business } = useBusinessSettings();
  const name = business?.name ?? "Trimora";
  const retentionMonths = Math.round((business?.data_retention_days ?? 730) / 30);

  return (
    <>
      <PageHeader eyebrow="Your data" title="Privacy notice" description="Short, plain and specific: what we collect when you book, why, and for how long." />
      <Prose>
        <section>
          <h2>Who we are</h2>
          <p>
            {name} ({business?.full_address ?? "Brussels, Belgium"}) is responsible for the personal data described
            here. Contact us at{" "}
            {business ? <a href={`mailto:${business.email}`}>{business.email}</a> : "the email address on this site"} for
            any privacy question or request.
          </p>
        </section>
        <section>
          <h2>What we collect</h2>
          <ul>
            <li>
              <strong>Booking details:</strong> your name, email address, phone number, any notes you add, and the
              service, barber, date and time you choose.
            </li>
            <li>
              <strong>Your account, if you create one:</strong> your name, email address, phone number and password
              (stored only in scrambled form, so nobody can read it), when you signed up and last logged in, and the
              appointments you book while logged in.
            </li>
            <li>
              <strong>Technical data:</strong> your IP address is used briefly to protect the booking system and
              log-in against abuse (rate limiting). It is not stored with your booking.
            </li>
          </ul>
          <p>
            You don't need an account to book. We don't use advertising or tracking cookies, and we never ask for
            payment details online. If you log in, we set two strictly necessary cookies: one keeps you logged in (for
            up to 30 days, or until you log out), the other protects our forms against misuse by other websites.
          </p>
        </section>
        <section>
          <h2>Why we use it</h2>
          <p>
            Only to manage your appointment: to reserve your time, send your confirmation and contact you if something
            changes. If you have an account, also to fill in your details when you book and show you your
            appointments. The legal basis is taking steps at your request before providing a service, and providing
            the account you asked for (Article 6(1)(b) GDPR). We do not use your details for marketing.
          </p>
        </section>
        <section>
          <h2>Who can see it</h2>
          <p>
            Authorised barbershop staff, our hosting provider, and our email delivery provider (Resend), which sends
            your confirmation on our behalf under a data processing agreement. We never sell your data.
          </p>
        </section>
        <section>
          <h2>How long we keep it</h2>
          <p>
            Your contact details are kept for about {retentionMonths} months after your appointment and then
            automatically anonymised. We keep anonymous appointment records for our accounts. An account nobody has
            logged in to for {retentionMonths} months is deleted automatically, unless it has an upcoming appointment.
            You can change your details or delete your account yourself at any time, under My account.
          </p>
        </section>
        <section>
          <h2>Your rights</h2>
          <p>
            You can ask us to access, correct or delete your data, to restrict or object to its use, or to receive a
            copy. You may also lodge a complaint with the Belgian Data Protection Authority
            (dataprotectionauthority.be).
          </p>
        </section>
      </Prose>
    </>
  );
}

export function BookingPolicyPage() {
  usePageTitle("Booking policy");
  const { data: business } = useBusinessSettings();
  const hours = business?.cancellation_notice_hours ?? 24;

  return (
    <>
      <PageHeader eyebrow="Before you book" title="Booking & cancellation policy" description="A few simple rules that keep the schedule fair for everyone." />
      <Prose>
        <section>
          <h2>Booking</h2>
          <p>
            Online bookings are confirmed immediately and you'll receive an email with your booking reference. You can
            book up to {business?.booking_window_days ?? 60} days ahead. For appointments less than{" "}
            {formatNotice(business?.min_booking_notice_minutes ?? 60)} away, please call us.
          </p>
        </section>
        <section>
          <h2>Payment</h2>
          <p>
            <strong>No online payment is required.</strong> You pay at the barbershop after your appointment, by card
            or cash. The price shown when you book is the price you pay.
          </p>
        </section>
        <section>
          <h2>Cancelling or rescheduling</h2>
          <p>
            Please let us know at least {hours} hours before your appointment by phone
            {business ? ` (${business.phone})` : ""} or by replying to your confirmation email, quoting your booking
            reference.
          </p>
          {business?.cancellation_policy && <p>{business.cancellation_policy}</p>}
        </section>
        <section>
          <h2>Late arrivals and no-shows</h2>
          <p>
            If you arrive more than 10 minutes late we may need to shorten your service or offer you a later time.
            Repeated no-shows may mean we ask for a deposit on future bookings.
          </p>
        </section>
        <p>
          Ready? <Link to="/book">Book your appointment</Link>.
        </p>
      </Prose>
    </>
  );
}
