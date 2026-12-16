import { IconLogout, IconMenu2 } from '@tabler/icons-react';
import { useState } from 'react';
import { Navigate, NavLink, Outlet, useLocation } from 'react-router';
import { landingPath, useAuth } from '../auth/AuthProvider';
import './layout.css';
import { ReviewBadge } from '../review/ReviewBadge';
import { labelOf, MORE_TAB, PAGES, pagesFor } from './pages';

/**
 * The signed-in frame: side menu (right; collapsible on tablets, fixed from 1200 px), phone tab bar, the h1 and the page.
 * Sizes switch in layout.css; both menus are always in the DOM and the CSS hides the one that does not apply.
 */
export function AppLayout() {
  const { state, signOut } = useAuth();
  const { pathname } = useLocation();
  // The page the menu was opened on: moving to another page closes it.
  const [openAt, setOpenAt] = useState<string | null>(null);
  const open = openAt === pathname;
  if (state.status !== 'signedIn') return null;

  const role = state.user.role;
  const page = PAGES.find((p) => p.path === pathname);
  // A page the role may not open (or that does not exist) goes to the role's own start page.
  if (!page || !(page.roles as readonly string[]).includes(role)) return <Navigate to={landingPath(role)} replace />;

  const allowed = pagesFor(role);
  const tabs = allowed.filter((p) => p.phone === 'tab');
  const moreActive = pathname === MORE_TAB.path || allowed.some((p) => p.phone === 'more' && p.path === pathname);

  return (
    <div className="app">
      <nav aria-label="القائمة الرئيسية" className="side" data-open={open} id="side-menu">
        <p className="side-user">{state.user.full_name}</p>
        {allowed.filter((p) => p.phone).map((p) => (
          <NavLink key={p.path} to={p.path} className="nav-item">
            <p.icon size={20} stroke={1.75} aria-hidden />
            {labelOf(p)}
            {p.path === '/review-queue' && <ReviewBadge />}
          </NavLink>
        ))}
        <button type="button" className="nav-item side-signout" onClick={() => void signOut()}>
          <IconLogout size={20} stroke={1.75} aria-hidden />
          تسجيل الخروج
        </button>
      </nav>
      <div className="content">
        <header className="topbar">
          <button
            type="button" className="burger" aria-label="القائمة" aria-expanded={open} aria-controls="side-menu"
            onClick={() => { setOpenAt(open ? null : pathname); }}
          >
            <IconMenu2 size={20} stroke={1.75} aria-hidden />
          </button>
        </header>
        <main className="main">
          <h1 className="page-title">{page.title}</h1>
          <Outlet />
        </main>
      </div>
      <nav aria-label="التبويبات" className="tabbar">
        {tabs.map((p) => (
          <NavLink key={p.path} to={p.path} className="tab">
            <p.icon size={22} stroke={1.75} aria-hidden />
            {labelOf(p)}
            {p.path === '/review-queue' && <ReviewBadge />}
          </NavLink>
        ))}
        <NavLink to={MORE_TAB.path} className={`tab${moreActive ? ' active' : ''}`} aria-current={moreActive ? 'page' : undefined}>
          <MORE_TAB.icon size={22} stroke={1.75} aria-hidden />
          {MORE_TAB.label}
        </NavLink>
      </nav>
    </div>
  );
}
