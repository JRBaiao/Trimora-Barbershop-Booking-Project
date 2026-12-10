import type { AppointmentConfirmation, BusinessSettings } from "./types";

function toIcsUtc(iso: string): string {
  return new Date(iso).toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
}

function escapeIcs(text: string): string {
  return text.replace(/\\/g, "\\\\").replace(/;/g, "\\;").replace(/,/g, "\\,").replace(/\r?\n/g, "\\n");
}

/** Build an iCalendar (.ics) file for the confirmed appointment. */
export function buildIcs(appointment: AppointmentConfirmation, business?: BusinessSettings | null): string {
  const shop = business?.name ?? "Trimora";
  const description = [
    `Booking reference: ${appointment.reference}`,
    `Barber: ${appointment.barber.full_name}`,
    "Payment at the barbershop after your appointment.",
    business ? `To cancel or reschedule call ${business.phone} and quote your reference.` : "",
  ]
    .filter(Boolean)
    .join("\n");

  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Trimora//Booking//EN",
    "CALSCALE:GREGORIAN",
    "METHOD:PUBLISH",
    "BEGIN:VEVENT",
    `UID:${appointment.reference}@trimora`,
    `DTSTAMP:${toIcsUtc(new Date().toISOString())}`,
    `DTSTART:${toIcsUtc(appointment.start)}`,
    `DTEND:${toIcsUtc(appointment.end)}`,
    `SUMMARY:${escapeIcs(`${appointment.service.name} at ${shop}`)}`,
    `DESCRIPTION:${escapeIcs(description)}`,
    business ? `LOCATION:${escapeIcs(business.full_address)}` : "",
    "BEGIN:VALARM",
    "TRIGGER:-PT2H",
    "ACTION:DISPLAY",
    `DESCRIPTION:${escapeIcs(`${appointment.service.name} at ${shop}`)}`,
    "END:VALARM",
    "END:VEVENT",
    "END:VCALENDAR",
  ].filter(Boolean);
  return lines.join("\r\n");
}

export function downloadIcs(appointment: AppointmentConfirmation, business?: BusinessSettings | null) {
  const blob = new Blob([buildIcs(appointment, business)], { type: "text/calendar;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `trimora-${appointment.reference}.ics`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
