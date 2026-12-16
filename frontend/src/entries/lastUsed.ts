const KEY = 'alomda.entry.last';

export interface LastUsed { chamber: number; potatoTypeId: number }

/** The last Chamber and Potato type saved on this device (it is a convenience, so a broken value is simply ignored). */
export function readLastUsed(): LastUsed | null {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) ?? 'null') as Partial<LastUsed> | null;
    return v && Number.isInteger(v.chamber) && Number.isInteger(v.potatoTypeId) ? (v as LastUsed) : null;
  } catch {
    return null;
  }
}

export function writeLastUsed(value: LastUsed): void {
  try { localStorage.setItem(KEY, JSON.stringify(value)); } catch { /* storage full or blocked: not needed */ }
}
