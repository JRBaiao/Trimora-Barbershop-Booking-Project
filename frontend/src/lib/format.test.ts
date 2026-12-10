import { describe, expect, it } from "vitest";

import {
  addDays,
  firstName,
  formatCalendarDate,
  formatDuration,
  formatLongDate,
  formatNotice,
  formatPrice,
  formatTime,
  formatTimeRange,
  fromIsoDate,
  initials,
  shopWeekdayIndex,
  telHref,
  toIsoDate,
  todayInShop,
  weekdayIndex,
} from "./format";

describe("formatPrice", () => {
  it("formats whole euro amounts without decimals", () => {
    expect(formatPrice("25.00")).toBe("€25");
    expect(formatPrice(65)).toBe("€65");
  });

  it("keeps cents when there are any", () => {
    expect(formatPrice("27.50")).toBe("€27.50");
  });
});

describe("formatDuration", () => {
  it.each([
    [20, "20 min"],
    [60, "1 h"],
    [90, "1 h 30 min"],
    [120, "2 h"],
  ])("%i minutes → %s", (minutes, expected) => {
    expect(formatDuration(minutes)).toBe(expected);
  });
});

describe("formatNotice", () => {
  it.each([
    [30, "30 minutes"],
    [60, "1 hour"],
    [90, "90 minutes"],
    [1440, "24 hours"],
  ])("%i minutes → %s", (minutes, expected) => {
    expect(formatNotice(minutes)).toBe(expected);
  });
});

describe("times are shown in the shop's timezone", () => {
  it("converts UTC instants to Brussels time in winter (UTC+1)", () => {
    expect(formatTime("2026-01-15T09:30:00Z")).toBe("10:30");
  });

  it("converts UTC instants to Brussels time in summer (UTC+2)", () => {
    expect(formatTime("2026-07-15T09:30:00Z")).toBe("11:30");
  });

  it("keeps offset-aware API timestamps unchanged", () => {
    expect(formatTimeRange("2026-03-10T14:00:00+01:00", "2026-03-10T14:45:00+01:00")).toBe("14:00 – 14:45");
  });

  it("formats long dates in the shop's timezone, not the viewer's", () => {
    // 23:30 UTC on 31 Dec is already 1 January in Brussels.
    // ICU versions differ on the comma after the weekday; both are fine.
    expect(formatLongDate("2026-12-31T23:30:00Z")).toMatch(/^Friday,? 1 January 2027$/);
    expect(formatLongDate("2026-12-31T23:30:00Z", "America/New_York")).toMatch(/^Thursday,? 31 December 2026$/);
  });
});

describe("calendar dates", () => {
  it("formats an ISO date regardless of timezone", () => {
    expect(formatCalendarDate("2026-03-29")).toMatch(/^Sunday,? 29 March$/);
    expect(formatCalendarDate("2026-03-29", { year: "numeric" })).toMatch(/^Sunday,? 29 March 2026$/);
  });

  it("round-trips between Date and YYYY-MM-DD", () => {
    expect(toIsoDate(fromIsoDate("2026-02-28"))).toBe("2026-02-28");
    expect(toIsoDate(addDays(fromIsoDate("2026-02-28"), 1))).toBe("2026-03-01");
  });

  it("adds days across a DST change without drifting", () => {
    expect(toIsoDate(addDays(fromIsoDate("2026-03-28"), 2))).toBe("2026-03-30");
  });

  it("uses Monday as the first weekday", () => {
    expect(weekdayIndex(fromIsoDate("2026-03-30"))).toBe(0); // Monday
    expect(weekdayIndex(fromIsoDate("2026-03-29"))).toBe(6); // Sunday
  });

  it("computes today in the shop's timezone", () => {
    const lateEvening = new Date("2026-06-30T22:30:00Z"); // 00:30 on 1 July in Brussels
    expect(todayInShop("Europe/Brussels", lateEvening)).toBe("2026-07-01");
    expect(todayInShop("UTC", lateEvening)).toBe("2026-06-30");
    expect(shopWeekdayIndex("Europe/Brussels", lateEvening)).toBe(2); // Wednesday
  });
});

describe("small helpers", () => {
  it("builds tel: links with digits only", () => {
    expect(telHref("+32 2 123 45 67")).toBe("tel:+3221234567");
  });

  it("extracts first names and initials", () => {
    expect(firstName("  Marco Ferreira ")).toBe("Marco");
    expect(initials("Yasmine El Amrani")).toBe("YE");
  });
});
