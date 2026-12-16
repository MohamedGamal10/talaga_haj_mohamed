import { zodResolver } from '@hookform/resolvers/zod';
import { useCallback, useRef, type BaseSyntheticEvent, useState } from 'react';
import { useForm, type DefaultValues, type FieldValues, type Path, type UseFormReturn } from 'react-hook-form';
import type { z } from 'zod';
import { ApiError, errorMessage, isApiError, NetworkError } from '../api/errors';

/** What went wrong with a save, other than a message under a field. */
export type SaveFailure =
  | { kind: 'error'; message: string }
  | { kind: 'stale'; message: string }
  | { kind: 'network' };

export interface ServerFormOptions<S extends z.ZodType<unknown, FieldValues>> {
  schema: S;
  defaultValues: DefaultValues<z.input<S>>;
  /** Sends the validated values. Throw (let the ApiError through) to report a failure; resolve when saved. */
  onSubmit: (values: z.output<S>, form: UseFormReturn<z.input<S>, unknown, z.output<S>>) => Promise<void>;
  /** API field name -> form field name when they differ (e.g. `sacks_count` is a field of both: only list the odd ones). */
  fieldMap?: Record<string, string>;
}

/**
 * The shared form approach (react-hook-form + zod): the schema validates before anything is sent, the server's
 * 422 messages land under the same fields, and a save can never run twice at once or be retried.
 * Returns `submit` (use as the form's onSubmit), `saving`, and `failure` (stale version, network, or a message with no field).
 */
export function useServerForm<S extends z.ZodType<unknown, FieldValues>>({ schema, defaultValues, onSubmit, fieldMap = {} }: ServerFormOptions<S>) {
  type In = z.input<S>;
  type Out = z.output<S>;
  // zodResolver's own typing cannot carry a generic schema through; the cast stays inside this hook.
  const form = useForm<In, unknown, Out>({ resolver: zodResolver(schema as never) as never, defaultValues, mode: 'onSubmit' });
  const [saving, setSaving] = useState(false);
  const [failure, setFailure] = useState<SaveFailure | null>(null);
  const inFlight = useRef(false); // a second tap in the same tick sees this before React re-renders `saving`

  const run = useCallback(async (values: Out) => {
    if (inFlight.current) return;
    inFlight.current = true;
    setSaving(true);
    setFailure(null);
    try {
      await onSubmit(values, form);
    } catch (error) {
      if (error instanceof NetworkError) setFailure({ kind: 'network' });
      else if (isApiError(error, 'stale_version')) setFailure({ kind: 'stale', message: error.detail });
      else if (error instanceof ApiError && error.status === 422 && applyFieldErrors(form, error, fieldMap)) { /* shown under the fields */ }
      else setFailure({ kind: 'error', message: errorMessage(error) });
    } finally {
      inFlight.current = false;
      setSaving(false);
    }
  }, [form, onSubmit, fieldMap]);

  const submit = (event?: BaseSyntheticEvent) => form.handleSubmit(run)(event);
  return { form, submit, saving, failure, clearFailure: () => { setFailure(null); } };
}

/** Puts the server's message under each field it names that this form has. Returns false when none matched. */
function applyFieldErrors<F extends FieldValues>(form: Pick<UseFormReturn<F>, 'getValues' | 'setError'>, error: ApiError, fieldMap: Record<string, string>): boolean {
  const known = Object.keys(form.getValues());
  let placed = false;
  for (const name of error.fields) {
    const field = fieldMap[name] ?? name;
    if (known.includes(field)) { form.setError(field as Path<F>, { type: 'server', message: error.detail }); placed = true; }
  }
  return placed;
}
