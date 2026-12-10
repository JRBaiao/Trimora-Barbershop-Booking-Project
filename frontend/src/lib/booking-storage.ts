import type { AppointmentConfirmation } from "./types";

/**
 * Booking progress and the latest confirmation live in sessionStorage only:
 * they survive a page refresh but disappear when the tab is closed, and are
 * never shared with other tabs or persisted on disk long-term.
 */
const DRAFT_KEY = "trimora.booking-draft.v1";
const CONFIRMATION_KEY = "trimora.last-booking.v1";

function read<T>(key: string): T | null {
  try {
    const raw = sessionStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : null;
  } catch {
    return null;
  }
}

function write(key: string, value: unknown) {
  try {
    sessionStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Storage may be unavailable (private mode, quota). Booking still works.
  }
}

export const bookingStorage = {
  readDraft: <T>() => read<T>(DRAFT_KEY),
  writeDraft: (draft: unknown) => write(DRAFT_KEY, draft),
  clearDraft: () => {
    try {
      sessionStorage.removeItem(DRAFT_KEY);
    } catch {
      /* ignore */
    }
  },
  readConfirmation: () => read<AppointmentConfirmation>(CONFIRMATION_KEY),
  writeConfirmation: (confirmation: AppointmentConfirmation) => write(CONFIRMATION_KEY, confirmation),
};
