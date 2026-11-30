import { lazy, Suspense, useEffect, type ReactNode } from 'react';
import { RouteLoading } from '@/components/route-loading';
import { QueryClient, QueryClientProvider, useQueryClient } from '@tanstack/react-query';
import { ErrorBoundary } from '@/components/error-boundary';
import { Toaster } from '@/components/ui/toaster';
import { TooltipProvider } from '@/components/ui/tooltip';
import NotFound from '@/pages/not-found';
const Workbench = lazy(() => import('@/pages/workbench'));
const Laboratory = lazy(() => import('@/pages/laboratory'));
const Compare = lazy(() => import('@/pages/compare'));
const Runs = lazy(() => import('@/pages/runs'));
const Model = lazy(() => import('@/pages/model'));
const Vascular = lazy(() => import('@/pages/vascular'));
import Home from '@/pages/home';
const V4Dashboard = lazy(() => import('@/pages/v4-dashboard'));
const Validation = lazy(() => import('@/pages/validation'));
const Results = lazy(() => import('@/pages/results'));
import { Shell } from '@/components/shell';
import { I18nProvider, useI18n } from '@/lib/i18n';
import { AuthProvider, useAuth } from '@/lib/auth';
import { ThemeProvider } from '@/lib/theme';
import { toast } from '@/hooks/use-toast';
import {
  Route,
  Switch,
  useLocation,
  Router as WouterRouter,
  Redirect,
} from 'wouter';

const queryClient = new QueryClient({ defaultOptions: { queries: { refetchOnWindowFocus: false, retry: 1 } } });


function Router() {
  return (
    // Keep a shared shell (sidebar, navbar) outside the boundary so it
    // survives a page crash.
    <Shell>
    <RoutedErrorBoundary>
      <Suspense fallback={<RouteLoading />}>
      <Switch>
        <Route path="/" component={V4Dashboard} />
        <Route path="/workspace" component={Home} />
        <Route path="/lab" component={Laboratory} />
        <Route path="/validation" component={Validation} />
        <Route path="/results" component={Results} />
        <Route path="/problem"><Redirect to="/" replace /></Route>
        <Route path="/invention"><Redirect to="/" replace /></Route>
        <Route path="/evidence"><Redirect to="/" replace /></Route>
        <Route path="/judge"><Redirect to="/" replace /></Route>
        <Route path="/vascular" component={Vascular} />
        <Route path="/analysis" component={Workbench} />
        <Route path="/compare" component={Compare} />
        <Route path="/runs" component={Runs} />
        <Route path="/model" component={Model} />
        {/* No sign-in in this build: old account links go to the dashboard */}
        <Route path="/login"><Redirect to="/" replace /></Route>
        <Route path="/signup"><Redirect to="/" replace /></Route>
        <Route path="/forgot-password"><Redirect to="/" replace /></Route>
        <Route path="/reset-password"><Redirect to="/" replace /></Route>
        <Route path="/auth/callback"><Redirect to="/" replace /></Route>
        <Route path="/account"><Redirect to="/" replace /></Route>
        <Route path="/admin"><Redirect to="/" replace /></Route>
        <Route component={NotFound} />
      </Switch>
      </Suspense>
    </RoutedErrorBoundary>
    </Shell>
  );
}

function RoutedErrorBoundary({ children }: { children: ReactNode }) {
  const [location] = useLocation();
  return <ErrorBoundary resetKey={location}>{children}</ErrorBoundary>;
}

/** One place that turns failed mutations into clear, translated feedback (401 → sign in, 403 → no permission). */
function MutationErrorBridge() {
  const qc = useQueryClient();
  const { t } = useI18n();
  const { session } = useAuth();
  useEffect(() => qc.getMutationCache().subscribe((event) => {
    if (event.type !== 'updated' || event.action.type !== 'error') return;
    if (event.mutation.meta?.handled) return;
    const err = event.action.error as { status?: number; message?: string; data?: { error?: string; detail?: unknown } };
    if (err?.status === 401) {
      toast({ title: t('auth.requiredTitle'), description: session ? t('auth.sessionExpired') : t('save.signInToSave'), variant: 'destructive' });
    } else if (err?.status === 403) {
      toast({ title: t('auth.forbiddenTitle'), description: typeof err.data?.detail === 'string' ? err.data.detail : t('auth.forbiddenBody'), variant: 'destructive' });
    } else if (err?.status === 422) {
      return; // validation errors are rendered next to the form fields by each page
    } else {
      toast({ title: t('common.error'), description: err?.data?.error ?? (err?.status ? t('err.server') : t('err.network')), variant: 'destructive' });
    }
  }), [qc, t, session]);
  return null;
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
      <I18nProvider>
        <AuthProvider>
          <TooltipProvider>
            <WouterRouter base={import.meta.env.BASE_URL.replace(/\/$/, '')}>
              <Router />
            </WouterRouter>
            <MutationErrorBridge />
            <Toaster />
          </TooltipProvider>
        </AuthProvider>
      </I18nProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

export default App;
