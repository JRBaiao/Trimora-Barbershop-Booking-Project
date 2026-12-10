import type { ImageName } from "./images";

/**
 * Marketing copy that is not managed in the database.
 *
 * Services, prices, barbers, opening hours and contact details all come from
 * the API (and are edited in Django admin). Replace the photography in
 * /public/images and the testimonials below with the shop's own.
 */

export const ESTABLISHED_YEAR = 2014;

/**
 * Staff and barbers sign in to the Django admin. The footer links to it unless
 * VITE_STAFF_LOGIN_URL is set to "" at build time (the production image sets
 * it from DJANGO_ADMIN_URL, or leaves it empty with STAFF_LOGIN_LINK=false).
 */
export const STAFF_LOGIN_URL = import.meta.env.VITE_STAFF_LOGIN_URL ?? "/admin/";

export const NAV_LINKS = [
  { label: "Services", to: "/services" },
  { label: "Barbers", to: "/barbers" },
  { label: "About", to: "/#about" },
  { label: "Visit", to: "/#visit" },
] as const;

export const GALLERY = [
  { image: "gallery-craft", alt: "A barber shaping a client's hair with scissors", tall: true },
  { image: "gallery-cut", alt: "Clipper work on a textured haircut", tall: false },
  { image: "gallery-shave", alt: "Traditional shave with warm lather", tall: false },
  { image: "gallery-chair", alt: "A vintage leather barber chair", tall: true },
  { image: "gallery-style", alt: "Blow-drying and styling after a cut", tall: false },
  { image: "gallery-beard", alt: "Detailed beard trimming with scissors", tall: false },
] as const satisfies readonly { image: ImageName; alt: string; tall: boolean }[];

export const TESTIMONIALS = [
  {
    quote:
      "Best fade I've had in Brussels, and I've tried most of them. Liam takes his time, explains what he's doing and the result lasts.",
    name: "Thomas V.",
    detail: "Skin Fade",
  },
  {
    quote:
      "The Premium Grooming is my monthly reset. Hot towel, a proper shave and twenty minutes where nobody can reach me.",
    name: "Karim B.",
    detail: "Premium Grooming",
  },
  {
    quote:
      "Booked online in under a minute, got a confirmation straight away and walked out with the cleanest beard line I've ever had.",
    name: "Pieter D.",
    detail: "Haircut and Beard",
  },
] as const;

export function faqItems(noticeHours: number) {
  return [
    {
      question: "Do I pay online when I book?",
      answer:
        "No. Online booking only reserves your chair. You pay at the barbershop after your appointment, by card or cash.",
    },
    {
      question: "How do I cancel or reschedule?",
      answer: `Call us or reply to your confirmation email, quoting your booking reference. Please let us know at least ${noticeHours} hours in advance so we can offer the time to someone else.`,
    },
    {
      question: "What happens if I'm running late?",
      answer:
        "We'll always do our best to fit you in. If you arrive more than 10 minutes late we may need to shorten your service or move you to the next free slot.",
    },
    {
      question: "Can I choose a specific barber?",
      answer:
        "Yes. Pick your barber while booking, or choose “Any available barber” to see every free time across the team.",
    },
    {
      question: "Do you accept walk-ins?",
      answer:
        "When a chair is free, absolutely. Booking ahead is the only way to guarantee your time, especially on Thursday evenings and Saturdays.",
    },
    {
      question: "Do you cut children's hair?",
      answer:
        "We welcome young gentlemen aged 8 and over for a Classic Haircut. For the youngest clients, a quieter weekday morning works best.",
    },
  ];
}
