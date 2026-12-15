import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import type { Role } from '../auth/AuthProvider';
import { renderAppAs } from '../test/render';

const labels = (nav: HTMLElement) => within(nav).getAllByRole('link').map((a) => a.textContent.trim());
const sideMenu = () => screen.getByRole('navigation', { name: 'القائمة الرئيسية' });
const tabBar = () => screen.getByRole('navigation', { name: 'التبويبات' });

const SIDE: Record<Role, string[]> = {
  clerk: ['دخول', 'خروج', 'تغيير كلمة المرور'],
  accountant: ['دخول', 'خروج', 'المراجعة', 'البيانات الأساسية', 'تغيير كلمة المرور'],
  admin: ['دخول', 'خروج', 'المراجعة', 'البيانات الأساسية', 'المستخدمون', 'تغيير كلمة المرور'],
};
const TABS: Record<Role, string[]> = {
  clerk: ['دخول', 'خروج', 'المزيد'],
  accountant: ['دخول', 'خروج', 'المراجعة', 'المزيد'],
  admin: ['دخول', 'خروج', 'المراجعة', 'المزيد'],
};
const MORE: Record<Role, string[]> = {
  clerk: ['تغيير كلمة المرور'],
  accountant: ['البيانات الأساسية', 'تغيير كلمة المرور'],
  admin: ['البيانات الأساسية', 'المستخدمون', 'تغيير كلمة المرور'],
};

describe.each(['clerk', 'accountant', 'admin'] as const)('navigation as %s', (role) => {
  it('side menu lists exactly the role\'s items and a sign-out button', async () => {
    renderAppAs(role, '/entries');
    await screen.findByRole('heading', { name: 'دخول' });
    expect(labels(sideMenu())).toEqual(SIDE[role]);
    expect(within(sideMenu()).getByRole('button', { name: 'تسجيل الخروج' })).toBeInTheDocument();
  });

  it('phone tab bar has the role\'s tabs only', async () => {
    renderAppAs(role, '/entries');
    await screen.findByRole('heading', { name: 'دخول' });
    expect(labels(tabBar())).toEqual(TABS[role]);
  });

  it('المزيد lists what the role may open and signs out', async () => {
    const user = userEvent.setup();
    renderAppAs(role, '/entries');
    await user.click(await within(await screen.findByRole('navigation', { name: 'التبويبات' })).findByRole('link', { name: 'المزيد' }));
    const more = await screen.findByRole('region', { name: 'المزيد' });
    expect(labels(more)).toEqual(MORE[role]);
    expect(within(more).getByRole('button', { name: 'تسجيل الخروج' })).toBeInTheDocument();
  });
});

describe('role guard', () => {
  it('sends a clerk who types the Review queue address to the clerk landing page', async () => {
    renderAppAs('clerk', '/review-queue');
    expect(await screen.findByRole('heading', { name: 'دخول' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'قائمة المراجعة' })).not.toBeInTheDocument();
  });
  it('sends an accountant away from the users page', async () => {
    renderAppAs('accountant', '/users');
    expect(await screen.findByRole('heading', { name: 'قائمة المراجعة' })).toBeInTheDocument();
  });
});
