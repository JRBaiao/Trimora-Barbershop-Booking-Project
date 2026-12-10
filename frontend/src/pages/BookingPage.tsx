import { useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { toast } from "sonner";

import { BookingSummary } from "@/components/booking/BookingSummary";
import { StepBarber } from "@/components/booking/StepBarber";
import { StepDateTime } from "@/components/booking/StepDateTime";
import { StepDetails } from "@/components/booking/StepDetails";
import { StepService } from "@/components/booking/StepService";
import { StepSummary } from "@/components/booking/StepSummary";
import { Stepper } from "@/components/booking/Stepper";
import { maxReachableStep, useBookingFlow } from "@/components/booking/useBookingFlow";
import { ApiError } from "@/lib/api";
import { type CustomerDetailsInput, emptyCustomerDetails } from "@/lib/booking-schema";
import { bookingStorage } from "@/lib/booking-storage";
import { usePageTitle } from "@/lib/hooks";
import {
  queryKeys,
  useBarbers,
  useBusinessSettings,
  useCreateAppointment,
  useCustomer,
  useServices,
} from "@/lib/queries";
import type { Customer } from "@/lib/types";
import { uuid } from "@/lib/utils";

/** The details form starts with what the customer typed, else their account's saved details. */
function initialDetails(details: CustomerDetailsInput | null, customer: Customer | null): CustomerDetailsInput {
  if (details) return details;
  if (!customer) return emptyCustomerDetails;
  return {
    ...emptyCustomerDetails,
    customer_name: customer.name,
    customer_email: customer.email,
    customer_phone: customer.phone,
  };
}

// Errors that mean "pick another time" rather than "fix your details".
const TIME_ERRORS = new Set([
  "slot_unavailable",
  "outside_working_hours",
  "insufficient_notice",
  "invalid_start_time",
  "past_appointment",
  "outside_booking_window",
]);

export function BookingPage() {
  usePageTitle("Book an appointment");
  const [searchParams] = useSearchParams();
  const flow = useBookingFlow(searchParams);
  const { state } = flow;
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const mutation = useCreateAppointment();
  const [serverErrors, setServerErrors] = useState<Record<string, string[]>>();

  const services = useServices();
  const allBarbers = useBarbers();
  const serviceBarbers = useBarbers(state.serviceId);
  const { data: settings } = useBusinessSettings();
  const customer = useCustomer();

  const service = services.data?.find((item) => item.id === state.serviceId);
  const preselectedBarber =
    typeof state.barber === "number" ? allBarbers.data?.find((barber) => barber.id === state.barber) : undefined;
  const barberLabel =
    state.barber === "any"
      ? "First available barber"
      : typeof state.barber === "number"
        ? (serviceBarbers.data ?? allBarbers.data)?.find((barber) => barber.id === state.barber)?.full_name
        : undefined;

  // Keep selections consistent with what the API currently offers.
  const { selectBarber, goTo } = flow;
  useEffect(() => {
    if (services.data && state.serviceId && !service) goTo(1);
  }, [services.data, state.serviceId, service, goTo]);
  useEffect(() => {
    if (
      typeof state.barber === "number" &&
      state.serviceId &&
      serviceBarbers.data &&
      !serviceBarbers.data.some((barber) => barber.id === state.barber)
    ) {
      selectBarber(null);
      toast.info("Please choose a barber", { description: "Your previous barber doesn't offer this service." });
    }
  }, [serviceBarbers.data, state.barber, state.serviceId, selectBarber]);

  // Move focus to the new step's heading so keyboard and screen-reader users follow along.
  const headingRef = useRef<HTMLHeadingElement>(null);
  const topRef = useRef<HTMLDivElement>(null);
  const firstRender = useRef(true);
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    const timer = window.setTimeout(() => {
      topRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      headingRef.current?.focus({ preventScroll: true });
    }, 280);
    return () => window.clearTimeout(timer);
  }, [state.step]);

  async function confirmBooking() {
    if (!service || !state.slot || !state.details) return;
    const idempotencyKey = state.idempotencyKey ?? uuid();
    try {
      const confirmation = await mutation.mutateAsync({
        service: service.id,
        barber: typeof state.barber === "number" ? state.barber : null,
        start: state.slot.start,
        customer_name: state.details.customer_name.trim(),
        customer_email: state.details.customer_email.trim(),
        customer_phone: state.details.customer_phone.trim(),
        notes: state.details.notes.trim(),
        accept_policy: state.details.accept_policy,
        idempotency_key: idempotencyKey,
        website: state.details.website ?? "",
      });
      bookingStorage.writeConfirmation(confirmation);
      flow.reset();
      void queryClient.invalidateQueries({ queryKey: ["availability"] });
      void queryClient.invalidateQueries({ queryKey: queryKeys.account });
      navigate("/book/confirmation", { state: { confirmation } });
    } catch (error) {
      if (!(error instanceof ApiError)) {
        toast.error("We couldn't complete your booking", { description: "Please try again." });
        return;
      }
      if (TIME_ERRORS.has(error.code)) {
        toast.error("Please choose another time", { description: error.message });
        void queryClient.invalidateQueries({ queryKey: ["availability"] });
        flow.clearSlot();
        flow.goTo(3);
      } else if (error.code === "validation_error") {
        setServerErrors(error.fields);
        toast.error("Please check your details", { description: error.message });
        flow.goTo(4);
      } else if (error.code === "duplicate_booking" || error.code === "idempotency_conflict") {
        flow.newAttempt();
        toast.error("This looks like a duplicate booking", { description: error.message });
      } else if (error.code === "rate_limited") {
        toast.error("Too many attempts", { description: error.message });
      } else {
        toast.error("We couldn't complete your booking", { description: error.message });
      }
    }
  }

  const reachable = maxReachableStep(state);
  let content: ReactNode = null;
  switch (state.step) {
    case 1:
      content = (
        <StepService
          headingRef={headingRef}
          services={services.data}
          isPending={services.isPending}
          isError={services.isError}
          onRetry={() => services.refetch()}
          selectedId={state.serviceId}
          onSelect={flow.selectService}
          onNext={flow.next}
          restrictTo={preselectedBarber?.services.map((item) => item.id)}
          barberName={preselectedBarber?.full_name}
        />
      );
      break;
    case 2:
      content = (
        <StepBarber
          headingRef={headingRef}
          barbers={serviceBarbers.data}
          isPending={serviceBarbers.isPending}
          isError={serviceBarbers.isError}
          onRetry={() => serviceBarbers.refetch()}
          selected={state.barber}
          onSelect={flow.selectBarber}
          onNext={flow.next}
          onBack={flow.back}
          serviceName={service?.name}
        />
      );
      break;
    case 3:
      content = (
        <StepDateTime
          headingRef={headingRef}
          service={service}
          barberChoice={state.barber}
          barbers={serviceBarbers.data}
          settings={settings}
          date={state.date}
          slot={state.slot}
          onDate={flow.selectDate}
          onSlot={flow.selectSlot}
          onNext={flow.next}
          onBack={flow.back}
        />
      );
      break;
    case 4:
      content = (
        <StepDetails
          // Re-created once the login is known, so saved details fill the form.
          key={customer?.email ?? "guest"}
          headingRef={headingRef}
          customer={customer}
          defaultValues={initialDetails(state.details, customer)}
          serverErrors={serverErrors}
          onSubmit={(details) => {
            setServerErrors(undefined);
            flow.setDetails(details);
            flow.goTo(5);
          }}
          onBack={flow.back}
        />
      );
      break;
    case 5:
      content =
        service && state.slot && state.date && state.details ? (
          <StepSummary
            headingRef={headingRef}
            service={service}
            barberLabel={barberLabel ?? "—"}
            date={state.date}
            slot={state.slot}
            details={state.details}
            settings={settings}
            isSubmitting={mutation.isPending}
            onEdit={flow.goTo}
            onConfirm={confirmBooking}
            onBack={flow.back}
          />
        ) : null;
      break;
  }

  return (
    <div ref={topRef} className="pt-28 pb-24 sm:pt-36">
      <div className="container-page">
        <header className="max-w-3xl">
          <p className="eyebrow flex items-center gap-4">
            <span className="hairline" aria-hidden="true" />
            Online booking
          </p>
          <h1 className="display mt-5 text-5xl text-white sm:text-6xl">Book your appointment</h1>
        </header>

        <div className="mt-10">
          <Stepper current={state.step} maxReachable={reachable} onSelect={flow.goTo} />
        </div>

        <div className="mt-12 grid gap-12 lg:grid-cols-12">
          <div className="lg:col-span-8">
            <div className="lg:hidden">
              <BookingSummary compact service={service} barberLabel={barberLabel} date={state.date} slot={state.slot} />
            </div>
            <AnimatePresence mode="wait" initial={false}>
              <motion.div
                key={state.step}
                initial={{ opacity: 0, x: 16 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -16 }}
                transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
              >
                {content}
              </motion.div>
            </AnimatePresence>
          </div>
          <div className="hidden lg:col-span-4 lg:block">
            <BookingSummary service={service} barberLabel={barberLabel} date={state.date} slot={state.slot} />
          </div>
        </div>
      </div>
    </div>
  );
}
