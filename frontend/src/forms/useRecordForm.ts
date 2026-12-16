import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import type { DefaultValues, FieldValues, Path, UseFormReturn } from 'react-hook-form';
import type { z } from 'zod';
import { api } from '../api/client';
import { errorMessage } from '../api/errors';
import { useRole } from '../auth/AuthProvider';
import { readLastUsed, writeLastUsed } from '../entries/lastUsed';
import { numberToInput } from '../format';
import type { StockFigures } from '../stock/stockOverride';
import { reactToRefusal } from '../stock/stockOverride';
import { todayIso } from './fields';
import { useServerForm } from './useServerForm';

/** What an Entry form and an Exit form have in common: the fields the shared flow reads and resets. */
interface FormOutput { weight: number; chamber_number: number; potato_type_id: number }
interface FormInput extends FieldValues { chamber_number: string; potato_type_id: string; date: string }

/** What the server answers to a save: `warnings` (e.g. sacks over Stock) and the new `version`. */
interface Saved { version?: number; warnings?: string[] }

export interface StockQuestion<Out> { message: string; figures: StockFigures; values: Out }

export interface RecordFormOptions<S extends z.ZodType<FormOutput, FormInput>, R extends { id: number; version: number }> {
  schema: S;
  /** The record being edited; none = add. */
  record?: R;
  /** The API path of the list, e.g. `/api/entries`. */
  endpoint: string;
  /** Query keys to refresh after a save. */
  invalidate: readonly string[];
  /** The blank form (strings), without the date and last-used values the hook fills in. */
  empty: z.input<S>;
  valuesOf: (record: R) => z.input<S>;
  onClose: () => void;
}

/**
 * The flow an Entry form and an Exit form share (react-hook-form + zod through useServerForm):
 * add keeps the form open and empty after «تم الحفظ», edit sends `version` and closes when saved; the Admin's stock override
 * question; the notices that must be read stay on screen; «إعادة التحميل» after a stale version. Mount it while the form is open.
 */
export function useRecordForm<S extends z.ZodType<FormOutput, FormInput>, R extends { id: number; version: number }>(
  { schema, record, endpoint, invalidate, empty, valuesOf, onClose }: RecordFormOptions<S, R>,
) {
  type In = z.input<S>;
  type Out = z.output<S>;
  const queryClient = useQueryClient();
  const { isAdmin } = useRole();
  const [version, setVersion] = useState(record?.version ?? 0);
  const [saved, setSaved] = useState(false);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [asking, setAsking] = useState<StockQuestion<Out> | null>(null);

  /** A new record starts with today and the last Chamber and Potato type used on this device (people are never guessed). */
  const blank = (last = readLastUsed()): In => ({
    ...empty, date: todayIso(), potato_type_id: last ? String(last.potatoTypeId) : '', chamber_number: last ? numberToInput(last.chamber) : '',
  });

  /** Sends the record (the same request again with `override_stock` after the Admin confirmed). Throws on failure. */
  const save = async (values: Out, override: boolean, form: UseFormReturn<In, unknown, Out>) => {
    const body = override ? { ...values, override_stock: true } : values;
    const result = record
      ? await api.put<Saved>(`${endpoint}/${String(record.id)}`, { ...body, version })
      : await api.post<Saved>(endpoint, body);
    await Promise.all(invalidate.map((key) => queryClient.invalidateQueries({ queryKey: [key] })));
    const notices = result.warnings ?? [];
    if (record) {
      setVersion(result.version ?? version);
      if (notices.length === 0) { onClose(); return; }
      setWarnings(notices); // stay open: the notice must be read
      return;
    }
    writeLastUsed({ chamber: values.chamber_number, potatoTypeId: values.potato_type_id });
    form.reset({ ...empty, date: todayIso(), potato_type_id: String(values.potato_type_id), chamber_number: numberToInput(values.chamber_number) });
    setSaved(true);
    setWarnings(notices);
  };

  const server = useServerForm({
    schema,
    defaultValues: (record ? valuesOf(record) : blank()) as DefaultValues<In>, // a generic schema's input cannot be proved a DefaultValues
    onSubmit: async (values, form) => {
      try {
        await save(values, false, form);
      } catch (error) {
        const handled = reactToRefusal(error, {
          isAdmin,
          ask: (r) => { setAsking({ message: r.message, figures: r.figures, values }); },
          weightError: (message) => { form.setError('weight' as Path<In>, { type: 'server', message }); },
        });
        if (!handled) throw error; // no figures (a clerk) or another error: the server's message is shown as it is
      }
    },
  });
  const { form, clearFailure } = server;

  // «تم الحفظ» goes away as soon as the next record is touched.
  useEffect(() => {
    const sub = form.watch(() => { setSaved(false); setWarnings([]); });
    return () => { sub.unsubscribe(); };
  }, [form]);

  const reload = async () => {
    if (!record) return;
    try {
      const fresh = await api.get<R>(`${endpoint}/${String(record.id)}`);
      form.reset(valuesOf(fresh));
      setVersion(fresh.version);
      clearFailure();
    } catch (error) {
      form.setError('root', { message: errorMessage(error) });
    }
  };

  return {
    ...server,
    saved,
    warnings,
    reload,
    /** The Admin's stock override question, once the server refused for stock. */
    asking,
    confirmOverride: async () => { if (asking) { await save(asking.values, true, form); setAsking(null); } },
    dismissOverride: () => { setAsking(null); },
  };
}
