import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterAll, afterEach, beforeAll } from 'vitest';
import { server } from './server';
import { installMatchMedia, setViewport } from './viewport';

// Mantine needs these browser APIs; jsdom has none of them.
installMatchMedia();
class NoopObserver { observe() {} unobserve() {} disconnect() {} }
Object.defineProperty(globalThis, 'ResizeObserver', { writable: true, value: NoopObserver });
Object.defineProperty(window.HTMLElement.prototype, 'scrollIntoView', { writable: true, value: () => {} });

beforeAll(() => { server.listen({ onUnhandledFrame: 'error' }); });
afterEach(() => { cleanup(); setViewport(375); server.resetHandlers(); document.cookie = 'csrf_token=; max-age=0'; });
afterAll(() => { server.close(); });

// The app loads some pages and forms lazily. Under many parallel workers their first import is cold and slow,
// which made the first test that opened one time out. Loading them here, before any test starts, takes that
// cost out of the test timeout (the import is cached for the whole test file).
await Promise.all([
  import('../auth/SignInPage'),
  import('../auth/ChangePasswordPage'),
  import('../entries/EntriesPage'),
  import('../exits/ExitsPage'),
  import('../review/ReviewQueuePage'),
  import('../layout/MorePage'),
  import('../basicdata/BasicDataPage'),
  import('../basicdata/BasicForm'),
  import('../entries/EntryForm'),
  import('../exits/ExitForm'),
  import('../users/UsersPage'),
  import('../users/UserForms'),
]);
