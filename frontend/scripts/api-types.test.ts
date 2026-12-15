import { expect, it } from 'vitest';
import { committed, generate } from './gen-api';

it('the committed API types match the backend OpenAPI document', async () => {
  expect(await generate()).toBe(committed());
}, 60_000);
