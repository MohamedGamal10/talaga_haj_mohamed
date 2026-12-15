import { ESLint } from 'eslint';
import tsParser from '@typescript-eslint/parser';
import { describe, expect, it } from 'vitest';
import { RTL_SYNTAX_RULES } from '../eslint.restrict.js';

async function lint(code: string) {
  const eslint = new ESLint({
    overrideConfigFile: true,
    overrideConfig: [{
      files: ['**/*.tsx'],
      languageOptions: { parser: tsParser, parserOptions: { ecmaFeatures: { jsx: true } } },
      rules: { 'no-restricted-syntax': ['error', ...RTL_SYNTAX_RULES] },
    }],
  });
  const [result] = await eslint.lintText(code, { filePath: 'x.tsx' });
  return result?.messages.map((m) => m.message) ?? [];
}

describe('RTL lint rules', () => {
  it.each([
    '<Box ml="md" />',
    '<Box mr={8} />',
    '<Box pl="md" />',
    '<Box pr="md" />',
    "<div style={{ marginLeft: 8 }} />",
    "<div style={{ paddingRight: 8 }} />",
    "<div style={{ left: 0 }} />",
    "<div style={{ right: 0 }} />",
    "<div style={{ textAlign: 'left' }} />",
    "<div style={{ textAlign: 'right' }} />",
    "<Box styles={{ root: { borderLeft: '1px solid' } }} />",
    "<Box styles={{ root: { 'margin-left': 4 } }} />",
  ])('rejects %s', async (code) => {
    expect((await lint(code)).length).toBeGreaterThan(0);
  });

  it.each([
    '<Box ms="md" me="md" ps={4} pe={4} />',
    "<div style={{ marginInlineStart: 8, paddingInlineEnd: 8, insetInlineStart: 0 }} />",
    "<div style={{ textAlign: 'start' }} />",
    "<Box styles={{ root: { borderInlineStart: '1px solid' } }} />",
  ])('accepts %s', async (code) => {
    expect(await lint(code)).toEqual([]);
  });
});
