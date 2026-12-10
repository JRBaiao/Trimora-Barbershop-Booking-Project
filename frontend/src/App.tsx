import { lazy, useEffect, type ComponentType } from "react";
import { Route, Routes } from "react-router";

import { Layout } from "@/components/layout/Layout";
import { HomePage } from "@/pages/HomePage";

const RELOAD_FLAG = "trimora:chunk-reload";

/**
 * Lazy-load a page module. The home page stays in the main bundle so the
 * landing view never waits on a second request; every other page is split.
 *
 * After a redeploy an open tab may request a chunk hash that no longer
 * exists. In that case reload once to pick up the new build instead of
 * rendering a blank page.
 */
function lazyPage<M extends Record<string, unknown>>(
  load: () => Promise<M>,
  name: keyof M & string,
) {
  return lazy(async () => {
    try {
      const module = await load();
      sessionStorage.removeItem(RELOAD_FLAG);
      return { default: module[name] as ComponentType };
    } catch (error) {
      if (!sessionStorage.getItem(RELOAD_FLAG)) {
        sessionStorage.setItem(RELOAD_FLAG, "1");
        window.location.reload();
        return new Promise<never>(() => {});
      }
      throw error;
    }
  });
}

const pages = {
  services: () => import("@/pages/ServicesPage"),
  barbers: () => import("@/pages/BarbersPage"),
  booking: () => import("@/pages/BookingPage"),
  confirmation: () => import("@/pages/ConfirmationPage"),
  legal: () => import("@/pages/LegalPages"),
  auth: () => import("@/pages/AuthPages"),
  account: () => import("@/pages/AccountPage"),
  accountSettings: () => import("@/pages/AccountSettingsPage"),
  notFound: () => import("@/pages/NotFoundPage"),
};

const ServicesPage = lazyPage(pages.services, "ServicesPage");
const BarbersPage = lazyPage(pages.barbers, "BarbersPage");
const BookingPage = lazyPage(pages.booking, "BookingPage");
const ConfirmationPage = lazyPage(pages.confirmation, "ConfirmationPage");
const PrivacyPage = lazyPage(pages.legal, "PrivacyPage");
const BookingPolicyPage = lazyPage(pages.legal, "BookingPolicyPage");
const LoginPage = lazyPage(pages.auth, "LoginPage");
const RegisterPage = lazyPage(pages.auth, "RegisterPage");
const ForgotPasswordPage = lazyPage(pages.auth, "ForgotPasswordPage");
const ResetPasswordPage = lazyPage(pages.auth, "ResetPasswordPage");
const AccountPage = lazyPage(pages.account, "AccountPage");
const AccountSettingsPage = lazyPage(pages.accountSettings, "AccountSettingsPage");
const NotFoundPage = lazyPage(pages.notFound, "NotFoundPage");

/**
 * Once the current page has settled, download the main pages in the
 * background so tapping a link opens them instantly. Skipped when the visitor
 * has asked to save data or is on a very slow connection.
 */
function usePrefetchPages() {
  useEffect(() => {
    const connection = (navigator as Navigator & { connection?: { saveData?: boolean; effectiveType?: string } })
      .connection;
    if (connection?.saveData || /(^|-)2g$/.test(connection?.effectiveType ?? "")) return;

    const prefetch = () => {
      for (const load of [pages.booking, pages.services, pages.barbers]) load().catch(() => {});
    };
    if ("requestIdleCallback" in window) {
      const id = window.requestIdleCallback(prefetch, { timeout: 4000 });
      return () => window.cancelIdleCallback(id);
    }
    const timer = setTimeout(prefetch, 2500);
    return () => clearTimeout(timer);
  }, []);
}

export function AppRoutes() {
  usePrefetchPages();
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route path="services" element={<ServicesPage />} />
        <Route path="barbers" element={<BarbersPage />} />
        <Route path="book" element={<BookingPage />} />
        <Route path="book/confirmation" element={<ConfirmationPage />} />
        <Route path="privacy" element={<PrivacyPage />} />
        <Route path="booking-policy" element={<BookingPolicyPage />} />
        <Route path="account" element={<AccountPage />} />
        <Route path="account/settings" element={<AccountSettingsPage />} />
        <Route path="account/login" element={<LoginPage />} />
        <Route path="account/register" element={<RegisterPage />} />
        <Route path="account/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="account/reset-password" element={<ResetPasswordPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
