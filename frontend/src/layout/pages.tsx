import {
  IconClipboardCheck, IconDatabase, IconDots, IconKey, IconPackageExport, IconPackageImport, IconUsers,
  type Icon,
} from '@tabler/icons-react';
import { Skeleton } from '@mantine/core';
import { lazy, Suspense, type ReactNode } from 'react';
import type { Role } from '../auth/AuthProvider';

/** Every page is code-split and loads on first use; staff and admin pages never cost the first load of a clerk. */
const EntriesPage = lazy(() => import('../entries/EntriesPage').then((m) => ({ default: m.EntriesPage })));
const ExitsPage = lazy(() => import('../exits/ExitsPage').then((m) => ({ default: m.ExitsPage })));
const ReviewQueuePage = lazy(() => import('../review/ReviewQueuePage').then((m) => ({ default: m.ReviewQueuePage })));
const MorePage = lazy(() => import('./MorePage').then((m) => ({ default: m.MorePage })));
const BasicDataPage = lazy(() => import('../basicdata/BasicDataPage'));
const UsersPage = lazy(() => import('../users/UsersPage').then((m) => ({ default: m.UsersPage })));

export interface PageDef {
  path: string;
  /** The page's h1. */
  title: string;
  /** The menu text when it differs from the title. */
  label?: string;
  icon: Icon;
  /** Roles that may open the page; the server still checks every call. */
  roles: readonly Role[];
  /** Where it shows on a phone: a bottom tab, or inside المزيد. Leave out to keep it out of every menu. */
  phone?: 'tab' | 'more';
  /** Drawn outside the layout by its own route in App (the forced password change has no menus). */
  standalone?: boolean;
  /** The page body (the layout draws the h1 and the menus). */
  element: ReactNode;
}

const ALL: readonly Role[] = ['admin', 'accountant', 'clerk'];
const STAFF: readonly Role[] = ['admin', 'accountant'];

function PageSkeleton() {
  return <Skeleton h={320} radius="md" aria-label="جارٍ التحميل" />;
}

const loading = (page: ReactNode) => <Suspense fallback={<PageSkeleton />}>{page}</Suspense>;

/**
 * The one list of pages: it gives the routes, the side menu, the phone tabs and the المزيد list, in this order.
 * A later ticket adds a page by adding one object here (or replacing `element` of an existing one).
 */
export const PAGES: readonly PageDef[] = [
  { path: '/entries', title: 'دخول', icon: IconPackageImport, roles: ALL, phone: 'tab', element: loading(<EntriesPage />) },
  { path: '/exits', title: 'خروج', icon: IconPackageExport, roles: ALL, phone: 'tab', element: loading(<ExitsPage />) },
  { path: '/review-queue', title: 'قائمة المراجعة', label: 'المراجعة', icon: IconClipboardCheck, roles: STAFF, phone: 'tab', element: loading(<ReviewQueuePage />) },
  { path: '/basic-data', title: 'البيانات الأساسية', icon: IconDatabase, roles: STAFF, phone: 'more', element: loading(<BasicDataPage />) },
  { path: '/users', title: 'المستخدمون', icon: IconUsers, roles: ['admin'], phone: 'more', element: loading(<UsersPage />) },
  { path: '/change-password', title: 'تغيير كلمة المرور', icon: IconKey, roles: ALL, phone: 'more', standalone: true, element: null },
  // The phone's المزيد page. It is reached by the tab, so it has no menu entry of its own.
  { path: '/more', title: 'المزيد', icon: IconDots, roles: ALL, element: loading(<MorePage />) },
];

export const MORE_TAB = { path: '/more', label: 'المزيد', icon: IconDots } as const;

export const pagesFor = (role: string) => PAGES.filter((p) => (p.roles as readonly string[]).includes(role));
export const labelOf = (p: PageDef) => p.label ?? p.title;
