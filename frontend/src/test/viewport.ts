/** A fake `window.matchMedia` driven by a width, so tests can render the phone, tablet or laptop layout. */
let width = 375;

export function setViewport(next: number): void {
  width = next;
}

function matches(query: string): boolean {
  const m = /\(min-width:\s*([\d.]+)(em|px)\)/.exec(query);
  if (!m) return false;
  const px = Number(m[1]) * (m[2] === 'em' ? 16 : 1);
  return width >= px;
}

export function installMatchMedia(): void {
  Object.defineProperty(window, 'matchMedia', {
    writable: true,
    value: (query: string) => ({
      get matches() { return matches(query); },
      media: query, onchange: null, addEventListener() {}, removeEventListener() {},
      addListener() {}, removeListener() {}, dispatchEvent: () => false,
    }),
  });
}
