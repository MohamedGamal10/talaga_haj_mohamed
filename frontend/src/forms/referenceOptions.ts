import { toArabicDigits } from '../format';

export interface ReferenceItem { id: number; name: string; phone?: string | null }

/** The same idea as the server's name normalization, only to spot a repeated name. */
export const plainName = (s: string) => s.trim().replace(/\s+/g, ' ').toLowerCase();

/** Dropdown options for a reference list. Two Sellers (or Buyers) may share a name: the phone is shown next to those names. */
export function referenceOptions(items: ReferenceItem[]): { value: string; label: string }[] {
  const counts = new Map<string, number>();
  for (const i of items) counts.set(plainName(i.name), (counts.get(plainName(i.name)) ?? 0) + 1);
  return items.map((i) => ({
    value: String(i.id),
    label: i.phone && (counts.get(plainName(i.name)) ?? 0) > 1 ? `${i.name} - ${toArabicDigits(i.phone)}` : i.name,
  }));
}
