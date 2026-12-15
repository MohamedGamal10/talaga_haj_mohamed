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
