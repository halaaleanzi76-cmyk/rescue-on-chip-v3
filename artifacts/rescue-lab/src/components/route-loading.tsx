/**
 * Full-height loading screen for lazily loaded pages (replaces the bare "…" that looked like a blank page).
 * Deliberately independent of I18nProvider: Suspense fallbacks can render outside providers, so the language
 * is read from <html lang>, which the i18n layer keeps in sync.
 */
export function RouteLoading() {
  const ar = typeof document !== 'undefined' && document.documentElement.lang === 'ar';
  return (
    <div className="min-h-[60vh] grid place-items-center" role="status" aria-live="polite" data-testid="route-loading">
      <div className="text-center">
        <div className="mx-auto h-10 w-10 rounded-full border-4 border-primary/20 border-t-primary animate-spin" />
        <p className="mt-4 font-semibold">{ar ? 'جارٍ التحميل…' : 'Loading…'}</p>
        <p className="mt-1 text-xs text-muted-foreground">
          {ar ? 'جارٍ تجهيز الصفحة والمختبر ثلاثي الأبعاد. قد يستغرق ذلك بضع ثوانٍ في المرة الأولى.' : 'Preparing the page and the 3D laboratory. This can take a few seconds the first time.'}
        </p>
      </div>
    </div>
  );
}
