/** Formatting helpers. All appointment times are shown in the shop's timezone. */

export const SHOP_TIMEZONE = "Europe/Brussels";
const LOCALE = "en-GB";

export function formatPrice(value: string | number): string {
  const amount = typeof value === "string" ? Number.parseFloat(value) : value;
  const whole = Number.isInteger(amount);
  return new Intl.NumberFormat("en-IE", {
    style: "currency",
    currency: "EUR",
    minimumFractionDigits: whole ? 0 : 2,
    maximumFractionDigits: 2,
  }).format(amount);
}

export function formatDuration(minutes: number): string {
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return rest ? `${hours} h ${rest} min` : `${hours} h`;
}

export function formatTime(iso: string, timeZone = SHOP_TIMEZONE): string {
  return new Intl.DateTimeFormat(LOCALE, { hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone }).format(
    new Date(iso),
  );
}

export function formatTimeRange(startIso: string, endIso: string, timeZone = SHOP_TIMEZONE): string {
  return `${formatTime(startIso, timeZone)} – ${formatTime(endIso, timeZone)}`;
}

export function formatLongDate(iso: string, timeZone = SHOP_TIMEZONE): string {
  return new Intl.DateTimeFormat(LOCALE, {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone,
  }).format(new Date(iso));
}

/** Format a calendar date ("YYYY-MM-DD"), independent of timezones. */
export function formatCalendarDate(isoDate: string, options?: Intl.DateTimeFormatOptions): string {
  const [year, month, day] = isoDate.split("-").map(Number);
  return new Intl.DateTimeFormat(LOCALE, {
    weekday: "long",
    day: "numeric",
    month: "long",
    timeZone: "UTC",
    ...options,
  }).format(new Date(Date.UTC(year, month - 1, day)));
}

/** "YYYY-MM-DD" for a Date using its local calendar fields (as react-day-picker does). */
export function toIsoDate(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

/** Local-midnight Date for a "YYYY-MM-DD" string. */
export function fromIsoDate(isoDate: string): Date {
  const [year, month, day] = isoDate.split("-").map(Number);
  return new Date(year, month - 1, day);
}

/** Today's date in the shop's timezone, as "YYYY-MM-DD". */
export function todayInShop(timeZone = SHOP_TIMEZONE, now = new Date()): string {
  // en-CA formats dates as YYYY-MM-DD.
  return new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).format(now);
}

/** Monday-based weekday index (0 = Monday … 6 = Sunday) for a local Date. */
export function weekdayIndex(date: Date): number {
  return (date.getDay() + 6) % 7;
}

/** Index of today's weekday in the shop's timezone (0 = Monday). */
export function shopWeekdayIndex(timeZone = SHOP_TIMEZONE, now = new Date()): number {
  return weekdayIndex(fromIsoDate(todayInShop(timeZone, now)));
}

export function addDays(date: Date, days: number): Date {
  const copy = new Date(date);
  copy.setDate(copy.getDate() + days);
  return copy;
}

export function telHref(phone: string): string {
  return `tel:${phone.replace(/[^\d+]/g, "")}`;
}

export function firstName(fullName: string): string {
  return fullName.trim().split(/\s+/)[0] ?? fullName;
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("");
}

/** "1 hour", "2 hours", "30 minutes" — for notice periods. */
export function formatNotice(minutes: number): string {
  if (minutes < 60 || minutes % 60 !== 0) return `${minutes} minutes`;
  const hours = minutes / 60;
  return `${hours} hour${hours === 1 ? "" : "s"}`;
}
