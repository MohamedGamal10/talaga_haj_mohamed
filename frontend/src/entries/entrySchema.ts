import { z } from 'zod';
import { isoDate, MSG, optionalText, positiveInt, positiveNumber, requiredId } from '../forms/fields';

/** The Entry form. Mirrors the backend's EntryIn (app/routers/entries.py); the form holds text, the output is the request body. */
export const entrySchema = z.object({
  seller_id: requiredId('اختر البائع'),
  potato_type_id: requiredId('اختر النوع'),
  chamber_number: positiveInt(MSG.chamber),
  weight: positiveNumber(MSG.weight),
  sacks_count: positiveInt(MSG.sacks),
  truck_number: optionalText,
  date: isoDate(),
  notes: optionalText,
});
