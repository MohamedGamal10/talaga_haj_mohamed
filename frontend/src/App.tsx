import { Center, Loader } from '@mantine/core';
import { Navigate, Route, Routes, useLocation } from 'react-router';
import { QueryProvider } from './api/query';
import { AuthProvider, landingPath, useAuth } from './auth/AuthProvider';
import { ChangePasswordPage } from './auth/ChangePasswordPage';
import { SignInPage } from './auth/SignInPage';
import { AppLayout } from './layout/AppLayout';
import { PAGES } from './layout/pages';
import type { ReactNode } from 'react';

function RequireSignIn({ children }: { children: ReactNode }) {
  const { state } = useAuth();
  const location = useLocation();
  if (state.status === 'loading') return <Center mih="100dvh"><Loader aria-label="جارٍ التحميل" /></Center>;
  if (state.status === 'signedOut') {
    return <Navigate to={`/sign-in?next=${encodeURIComponent(location.pathname + location.search)}`} replace />;
  }
  if (state.user.must_change_password && location.pathname !== '/change-password') {
    return <Navigate to="/change-password" replace />; // before any other page
  }
  return children;
}

function Landing() {
  const { state } = useAuth();
  return state.status === 'signedIn' ? <Navigate to={landingPath(state.user.role)} replace /> : null;
}

/** Everything inside the providers and the router; main.tsx and the test harness supply those. */
export function App() {
  return (
    <AuthProvider>
      <QueryProvider>
      <Routes>
        <Route path="/sign-in" element={<SignInPage />} />
        {/* Standalone: the forced password change has no menus. */}
        <Route path="/change-password" element={<RequireSignIn><ChangePasswordPage /></RequireSignIn>} />
        <Route element={<RequireSignIn><AppLayout /></RequireSignIn>}>
          {PAGES.filter((p) => !p.standalone).map((p) => <Route key={p.path} path={p.path} element={p.element} />)}
        </Route>
        <Route path="*" element={<RequireSignIn><Landing /></RequireSignIn>} />
      </Routes>
      </QueryProvider>
    </AuthProvider>
  );
}
