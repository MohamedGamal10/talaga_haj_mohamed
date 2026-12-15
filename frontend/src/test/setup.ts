import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterAll, afterEach, beforeAll } from 'vitest';
import { server } from './server';

// Mantine needs these browser APIs; jsdom has none of them.
Object.defineProperty(window, 'matchMedia', {
  writable: true,
  value: (query: string) => ({
    matches: false, media: query, onchange: null, addEventListener() {}, removeEventListener() {},
    addListener() {}, removeListener() {}, dispatchEvent: () => false,
  }),
});
class NoopObserver { observe() {} unobserve() {} disconnect() {} }
Object.defineProperty(globalThis, 'ResizeObserver', { writable: true, value: NoopObserver });
Object.defineProperty(window.HTMLElement.prototype, 'scrollIntoView', { writable: true, value: () => {} });

beforeAll(() => { server.listen({ onUnhandledFrame: 'error' }); });
afterEach(() => { cleanup(); server.resetHandlers(); document.cookie = 'csrf_token=; max-age=0'; });
afterAll(() => { server.close(); });
