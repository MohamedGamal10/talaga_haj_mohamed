import { z } from 'zod';
import { isoDate, MSG, optionalText, positiveInt, positiveNumber, requiredId } from '../forms/fields';

/**
 * The Exit form. Mirrors the backend's ExitIn (app/routers/exits.py); the form holds text, the output is the request body.
 * A clerk's form has no price: the field is not rendered and the output has no `price_per_unit` key at all.
 * Staff must give a price (the server answers 422 `price_required` without one).
 */
export function exitSchema(staff: boolean) {
  return z.object({
    buyer_id: requiredId('اختر المشتري'),
    seller_id: requiredId('اختر البائع'),
    potato_type_id: requiredId('اختر النوع'),
    chamber_number: positiveInt(MSG.chamber),
    weight: positiveNumber(MSG.weight),
    sacks_count: positiveInt(MSG.sacks),
    price_per_unit: staff ? positiveNumber(MSG.price) : z.string().optional().transform((): undefined => undefined),
    date: isoDate(),
    notes: optionalText,
  });
}
