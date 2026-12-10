import { QueryClient, keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError, api } from "./api";
import type { AppointmentRequest, Customer, SessionInfo } from "./types";

export const queryKeys = {
  services: ["services"] as const,
  barbers: (service?: number | null) => ["barbers", { service: service ?? null }] as const,
  settings: ["business-settings"] as const,
  availability: (service: number, date: string, barber: number | null) =>
    ["availability", { service, date, barber }] as const,
  session: ["session"] as const,
  /** Everything that belongs to the logged-in customer. */
  account: ["account"] as const,
  myAppointments: ["account", "appointments"] as const,
};

export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 60_000,
        refetchOnWindowFocus: false,
        // Retry network/server problems, never client errors.
        retry: (failureCount, error) =>
          failureCount < 2 && (!(error instanceof ApiError) || error.status === 0 || error.status >= 500),
      },
      mutations: { retry: false },
    },
  });
}

export function useServices() {
  return useQuery({ queryKey: queryKeys.services, queryFn: ({ signal }) => api.services(signal), staleTime: 5 * 60_000 });
}

export function useBarbers(service?: number | null) {
  return useQuery({
    queryKey: queryKeys.barbers(service),
    queryFn: ({ signal }) => api.barbers({ service }, signal),
    staleTime: 5 * 60_000,
  });
}

export function useBusinessSettings() {
  return useQuery({
    queryKey: queryKeys.settings,
    queryFn: ({ signal }) => api.settings(signal),
    staleTime: 10 * 60_000,
  });
}

export function useAvailability(service: number | null, date: string | null, barber: number | null) {
  return useQuery({
    queryKey: queryKeys.availability(service ?? 0, date ?? "", barber),
    queryFn: ({ signal }) => api.availability({ service: service!, date: date!, barber }, signal),
    enabled: Boolean(service && date),
    // Availability changes as people book: keep it fresh.
    staleTime: 20_000,
    refetchOnWindowFocus: true,
    placeholderData: keepPreviousData,
  });
}

export function useCreateAppointment() {
  return useMutation({ mutationFn: (payload: AppointmentRequest) => api.createAppointment(payload) });
}

// ---- Customer accounts -------------------------------------------------------

/** Who is logged in on the website (a customer, never staff). */
export function useSession() {
  return useQuery({
    queryKey: queryKeys.session,
    queryFn: ({ signal }) => api.session(signal),
    staleTime: 5 * 60_000,
    // Notice a log-in or log-out made in another tab.
    refetchOnWindowFocus: true,
  });
}

/** The logged-in customer, or null for guests (and while the session loads). */
export function useCustomer(): Customer | null {
  return useSession().data?.customer ?? null;
}

/** Log-in, sign-up, log-out and password reset all answer with the new session. */
function useSessionMutation<Variables>(mutationFn: (variables: Variables) => Promise<SessionInfo>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn,
    onSuccess: (session) => {
      queryClient.removeQueries({ queryKey: queryKeys.account });
      queryClient.setQueryData(queryKeys.session, session);
    },
  });
}

export const useLogin = () => useSessionMutation(api.login);
export const useRegister = () => useSessionMutation(api.register);
export const useLogout = () => useSessionMutation(() => api.logout());
export const useConfirmPasswordReset = () => useSessionMutation(api.confirmPasswordReset);
export const useDeleteAccount = () => useSessionMutation(api.deleteAccount);

/** A change to the logged-in customer's own account; the answer is their updated session. */
function useAccountUpdate<Variables>(mutationFn: (variables: Variables) => Promise<SessionInfo>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn,
    onSuccess: (session) => queryClient.setQueryData(queryKeys.session, session),
  });
}

export const useUpdateProfile = () => useAccountUpdate(api.updateProfile);
export const useChangePassword = () => useAccountUpdate(api.changePassword);

export function useRequestPasswordReset() {
  return useMutation({ mutationFn: (email: string) => api.requestPasswordReset(email) });
}

export function useMyAppointments(enabled: boolean) {
  return useQuery({
    queryKey: queryKeys.myAppointments,
    queryFn: ({ signal }) => api.myAppointments(signal),
    enabled,
    staleTime: 30_000,
  });
}
