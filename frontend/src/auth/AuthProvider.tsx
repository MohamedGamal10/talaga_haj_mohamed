import { createContext, use, useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { api, onPasswordChangeRequired, onSessionLost } from '../api/client';
import { ApiError } from '../api/errors';
import type { components } from '../api/schema';

export type Role = 'admin' | 'accountant' | 'clerk';
/** The API types `role` as plain text; the three roles are fixed (ADR 0001). */
export type User = Omit<components['schemas']['app__routers__auth__UserOut'], 'role'> & { role: Role };

type State = { status: 'loading' } | { status: 'signedOut' } | { status: 'signedIn'; user: User };

interface AuthValue {
  state: State;
  /** Resolves with the safe `next` path the server returned. Throws ApiError with the Arabic message. */
  signIn: (credentials: { username: string; password: string; rememberMe: boolean; next?: string }) => Promise<string>;
  /** Ends only this device's Session. */
  signOut: () => Promise<void>;
  /** Replaces the signed-in user (after the password was changed). */
  setUser: (user: User) => void;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<State>({ status: 'loading' });

  useEffect(() => {
    const controller = new AbortController();
    api.get<User>('/api/auth/me', { signal: controller.signal }).then(
      (user) => { setState({ status: 'signedIn', user }); },
      (error: unknown) => {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.status === 401) setState({ status: 'signedOut' });
        else setState({ status: 'signedOut' }); // unreachable server: show the sign-in page, its error text explains
      },
    );
    return () => { controller.abort(); };
  }, []);

  useEffect(() => onSessionLost(() => { setState({ status: 'signedOut' }); }), []);

  useEffect(() => onPasswordChangeRequired(() => {
    setState((s) => s.status === 'signedIn' ? { status: 'signedIn', user: { ...s.user, must_change_password: true } } : s);
  }), []);

  const setUser = useCallback((user: User) => { setState({ status: 'signedIn', user }); }, []);

  const signIn = useCallback<AuthValue['signIn']>(async ({ username, password, rememberMe, next }) => {
    const out = await api.post<{ user: User; next: string }>('/api/auth/login', {
      username, password, remember_me: rememberMe, next: next ?? null,
    });
    setState({ status: 'signedIn', user: out.user });
    return out.next;
  }, []);

  const signOut = useCallback(async () => {
    try {
      await api.post('/api/auth/logout');
    } catch {
      // the Session may already be gone; either way this device is signed out
    } finally {
      setState({ status: 'signedOut' });
    }
  }, []);

  const value = useMemo(() => ({ state, signIn, signOut, setUser }), [state, signIn, signOut, setUser]);
  return <AuthContext value={value}>{children}</AuthContext>;
}

export function useAuth(): AuthValue {
  const value = use(AuthContext);
  if (!value) throw new Error('useAuth must be used inside AuthProvider');
  return value;
}

/** The signed-in user's role, and the two questions every screen asks about it. `role` is null while nobody is signed in. */
export function useRole(): { user: User | null; role: Role | null; isAdmin: boolean; isStaff: boolean } {
  const { state } = useAuth();
  if (state.status !== 'signedIn') return { user: null, role: null, isAdmin: false, isStaff: false };
  const role = state.user.role;
  return { user: state.user, role, isAdmin: role === 'admin', isStaff: role !== 'clerk' };
}

/** Where each role starts (spec #36: Clerk and Admin -> Entries, Accountant -> Review queue). */
export function landingPath(role: Role): string {
  return role === 'accountant' ? '/review-queue' : '/entries';
}
