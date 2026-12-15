import { Stack } from '@mantine/core';
import { IconLogout } from '@tabler/icons-react';
import { NavLink } from 'react-router';
import { useAuth } from '../auth/AuthProvider';
import { labelOf, pagesFor } from './pages';

/** The phone's المزيد: what the role may open besides the tabs, and sign out. */
export function MorePage() {
  const { state, signOut } = useAuth();
  if (state.status !== 'signedIn') return null;
  const items = pagesFor(state.user.role).filter((p) => p.phone === 'more');
  return (
    <Stack component="section" aria-label="المزيد" gap="xs">
      {items.map((p) => (
        <NavLink key={p.path} to={p.path} className="nav-item">
          <p.icon size={20} stroke={1.75} aria-hidden />
          {labelOf(p)}
        </NavLink>
      ))}
      <button type="button" className="nav-item" onClick={() => void signOut()}>
        <IconLogout size={20} stroke={1.75} aria-hidden />
        تسجيل الخروج
      </button>
    </Stack>
  );
}
