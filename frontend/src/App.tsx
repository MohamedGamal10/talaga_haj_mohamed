import { Center, Loader } from '@mantine/core';
import { Navigate, Route, Routes, useLocation } from 'react-router';
import { AuthProvider, landingPath, useAuth } from './auth/AuthProvider';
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
      <Routes>
        <Route path="/sign-in" element={<SignInPage />} />
        <Route element={<RequireSignIn><AppLayout /></RequireSignIn>}>
          {PAGES.map((p) => <Route key={p.path} path={p.path} element={p.element} />)}
        </Route>
        <Route path="*" element={<RequireSignIn><Landing /></RequireSignIn>} />
      </Routes>
    </AuthProvider>
  );
}
