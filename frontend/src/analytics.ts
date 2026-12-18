/**
 * Google Analytics 4, for real usage data (DAU / MAU) of the live site.
 * Loaded only when VITE_GA_ID is set at build time (production); development sends nothing.
 * Page changes inside the React app are counted by GA4's enhanced measurement (browser history events),
 * which is on by default for a new web stream.
 */
type Gtag = (...args: unknown[]) => void;

declare global {
  interface Window {
    dataLayer?: unknown[];
    gtag?: Gtag;
  }
}

export function startAnalytics(measurementId: string | undefined = import.meta.env.VITE_GA_ID): void {
  const id = measurementId?.trim();
  if (!id || !/^G-[A-Z0-9]+$/i.test(id)) return;

  const script = document.createElement("script");
  script.async = true;
  script.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(id)}`;
  document.head.appendChild(script);

  window.dataLayer = window.dataLayer ?? [];
  window.gtag = function gtag() {
    // gtag.js expects the `arguments` object itself, not an array.
    // eslint-disable-next-line prefer-rest-params
    window.dataLayer!.push(arguments);
  };
  window.gtag("js", new Date());
  window.gtag("config", id);
}
