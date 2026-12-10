import { useCallback, useEffect, useMemo, useReducer } from "react";

import { type CustomerDetailsInput, emptyCustomerDetails } from "@/lib/booking-schema";
import { bookingStorage } from "@/lib/booking-storage";
import type { Slot } from "@/lib/types";
import { uuid } from "@/lib/utils";

export type Step = 1 | 2 | 3 | 4 | 5;
export type BarberChoice = number | "any" | null;

export const STEPS: { step: Step; label: string }[] = [
  { step: 1, label: "Service" },
  { step: 2, label: "Barber" },
  { step: 3, label: "Date & time" },
  { step: 4, label: "Your details" },
  { step: 5, label: "Review" },
];

export interface BookingState {
  step: Step;
  serviceId: number | null;
  barber: BarberChoice;
  date: string | null;
  slot: Slot | null;
  details: CustomerDetailsInput | null;
  /** One key per booking attempt: makes retries and double clicks safe. */
  idempotencyKey: string | null;
}

type Action =
  | { type: "service"; serviceId: number }
  | { type: "barber"; barber: BarberChoice }
  | { type: "date"; date: string }
  | { type: "slot"; slot: Slot }
  | { type: "clearSlot" }
  | { type: "details"; details: CustomerDetailsInput }
  | { type: "goTo"; step: Step }
  | { type: "newAttempt" }
  | { type: "reset" };

const initialState: BookingState = {
  step: 1,
  serviceId: null,
  barber: null,
  date: null,
  slot: null,
  details: null,
  idempotencyKey: null,
};

/** The furthest step the current selections allow. */
export function maxReachableStep(state: BookingState): Step {
  if (!state.serviceId) return 1;
  if (state.barber === null) return 2;
  if (!state.slot) return 3;
  if (!state.details) return 4;
  return 5;
}

function reducer(state: BookingState, action: Action): BookingState {
  switch (action.type) {
    case "service":
      if (action.serviceId === state.serviceId) return state;
      // A different service has a different duration: times must be re-chosen.
      return { ...state, serviceId: action.serviceId, slot: null, idempotencyKey: null };
    case "barber":
      if (action.barber === state.barber) return state;
      return { ...state, barber: action.barber, slot: null, idempotencyKey: null };
    case "date":
      if (action.date === state.date) return state;
      return { ...state, date: action.date, slot: null, idempotencyKey: null };
    case "slot":
      return { ...state, slot: action.slot, idempotencyKey: null };
    case "clearSlot":
      return { ...state, slot: null, idempotencyKey: null, step: Math.min(state.step, 3) as Step };
    case "details":
      return { ...state, details: action.details, idempotencyKey: state.idempotencyKey ?? uuid() };
    case "goTo":
      return { ...state, step: Math.min(action.step, maxReachableStep(state)) as Step };
    case "newAttempt":
      return { ...state, idempotencyKey: uuid() };
    case "reset":
      return initialState;
  }
}

type StoredDraft = Pick<BookingState, "step" | "serviceId" | "barber" | "date" | "slot">;

function init(params: URLSearchParams): BookingState {
  // Only selections are kept across refreshes; personal details never are.
  const stored = bookingStorage.readDraft<StoredDraft>();
  const state: BookingState = { ...initialState, ...(stored ?? {}), details: null, idempotencyKey: null };

  const serviceParam = Number(params.get("service"));
  const barberParam = params.get("barber");
  if (serviceParam > 0 || barberParam) {
    // Arriving from a "Book now" link starts a fresh booking.
    state.serviceId = serviceParam > 0 ? serviceParam : null;
    state.barber = barberParam === "any" ? "any" : Number(barberParam) > 0 ? Number(barberParam) : null;
    state.date = null;
    state.slot = null;
    state.step = state.serviceId ? 2 : 1;
  }
  state.step = Math.min(state.step, maxReachableStep(state)) as Step;
  return state;
}

export function useBookingFlow(params: URLSearchParams) {
  const [state, dispatch] = useReducer(reducer, params, init);

  useEffect(() => {
    const { step, serviceId, barber, date, slot } = state;
    bookingStorage.writeDraft({ step, serviceId, barber, date, slot } satisfies StoredDraft);
  }, [state]);

  const actions = useMemo(
    () => ({
      selectService: (serviceId: number) => dispatch({ type: "service", serviceId }),
      selectBarber: (barber: BarberChoice) => dispatch({ type: "barber", barber }),
      selectDate: (date: string) => dispatch({ type: "date", date }),
      selectSlot: (slot: Slot) => dispatch({ type: "slot", slot }),
      clearSlot: () => dispatch({ type: "clearSlot" }),
      setDetails: (details: CustomerDetailsInput) => dispatch({ type: "details", details }),
      goTo: (step: Step) => dispatch({ type: "goTo", step }),
      newAttempt: () => dispatch({ type: "newAttempt" }),
      reset: () => {
        bookingStorage.clearDraft();
        dispatch({ type: "reset" });
      },
    }),
    [],
  );

  const next = useCallback(() => dispatch({ type: "goTo", step: Math.min(state.step + 1, 5) as Step }), [state.step]);
  const back = useCallback(() => dispatch({ type: "goTo", step: Math.max(state.step - 1, 1) as Step }), [state.step]);

  return { state, ...actions, next, back, emptyDetails: emptyCustomerDetails };
}
