import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';

const file = (p: string) => join(process.cwd(), p); // vitest runs from frontend/
const read = (p: string) => readFileSync(file(p), 'utf8');

describe('web app manifest', () => {
  const manifest = JSON.parse(read('public/manifest.webmanifest')) as {
    name: string; short_name: string; lang: string; dir: string; display: string; start_url: string;
    icons: { src: string; sizes: string; type: string; purpose?: string }[];
  };

  it('is Arabic, RTL and installable as a standalone app', () => {
    expect(manifest.name).toBe('ثلاجة الحاج محمد حميدة');
    expect(manifest.short_name).toBeTruthy();
    expect(manifest.lang).toBe('ar');
    expect(manifest.dir).toBe('rtl');
    expect(manifest.display).toBe('standalone');
    expect(manifest.start_url).toBe('/');
  });

  it('has 192 and 512 px icons that exist', () => {
    for (const size of ['192x192', '512x512']) {
      const icon = manifest.icons.find((i) => i.sizes === size && i.type === 'image/png');
      expect(icon, size).toBeDefined();
      expect(existsSync(file(`public${icon?.src ?? ''}`))).toBe(true);
    }
  });

  it('is linked from index.html, and no service worker is registered', () => {
    expect(read('index.html')).toContain('<link rel="manifest" href="/manifest.webmanifest"');
    expect(read('src/main.tsx')).not.toContain('serviceWorker');
  });
});
