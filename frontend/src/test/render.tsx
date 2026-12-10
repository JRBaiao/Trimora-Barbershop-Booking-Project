import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";

import { AppRoutes } from "@/App";

/**
 * Load the app's lazily split pages before a test file runs. The first import
 * of a page compiles it and its dependencies, which on a slow CI machine can
 * use up a test's whole wait for the page to appear. Use as `beforeAll(preloadPages, 30_000)`.
 */
export async function preloadPages() {
  await Promise.all([
    import("@/pages/ServicesPage"),
    import("@/pages/BarbersPage"),
    import("@/pages/BookingPage"),
    import("@/pages/ConfirmationPage"),
    import("@/pages/LegalPages"),
    import("@/pages/AuthPages"),
    import("@/pages/AccountPage"),
    import("@/pages/AccountSettingsPage"),
    import("@/pages/NotFoundPage"),
  ]);
}

/** Render the whole app (layout and routes) at the given URL. */
export function renderApp(url = "/") {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: Infinity }, mutations: { retry: false } },
  });
  const user = userEvent.setup();
  const view = render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[url]}>
        <AppRoutes />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { ...view, user, queryClient };
}
