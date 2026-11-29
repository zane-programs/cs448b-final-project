// Checks syntax colouring of MDX: the grammar in tools/mdx-typescript-vscode, run through the
// same tokenizer VS Code uses. It asks what kind of thing each word is (keyword, string,
// comment…); a theme then turns those kinds into colours.
//
// The grammar builds on two that are not in this repository: the MDX extension's and VS Code's
// own TypeScript grammar. Where either is missing (another machine, CI), the tests are skipped.

import assert from 'node:assert/strict'
import { existsSync, globSync, readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { homedir } from 'node:os'
import { test } from 'node:test'
import oniguruma from 'vscode-oniguruma'
import textmate from 'vscode-textmate'

const grammars = {
  'source.mdx.typescript': 'tools/mdx-typescript-vscode/syntaxes/mdx-typescript.tmLanguage.json',
  'source.mdx': globSync(`${homedir()}/.vscode/extensions/unifiedjs.vscode-mdx-*/syntaxes/source.mdx.tmLanguage`).at(
    -1,
  ),
  'source.tsx':
    '/Applications/Visual Studio Code.app/Contents/Resources/app/extensions/typescript-basics/syntaxes/TypeScriptReact.tmLanguage.json',
}
const missing = Object.values(grammars).some((file) => !file || !existsSync(file))

/** Tokenize `text`; returns, per line, each piece of text with the scopes the grammar gave it. */
async function tokenize(text) {
  const wasm = readFileSync(createRequire(import.meta.url).resolve('vscode-oniguruma/release/onig.wasm')).buffer
  const registry = new textmate.Registry({
    onigLib: oniguruma.loadWASM(wasm).then(() => ({
      createOnigScanner: (patterns) => new oniguruma.OnigScanner(patterns),
      createOnigString: (string) => new oniguruma.OnigString(string),
    })),
    loadGrammar: async (scope) =>
      grammars[scope] ? textmate.parseRawGrammar(readFileSync(grammars[scope], 'utf8'), grammars[scope]) : null,
  })
  const grammar = await registry.loadGrammar('source.mdx.typescript')
  let state = textmate.INITIAL
  return text.split('\n').map((line) => {
    const result = grammar.tokenizeLine(line, state)
    state = result.ruleStack
    return result.tokens.map((token) => ({ text: line.slice(token.startIndex, token.endIndex), scopes: token.scopes }))
  })
}

/** The scopes of the first token on `line` whose text is `word`. */
const scopesOf = (lines, line, word) => lines[line].find((token) => token.text === word)?.scopes.join(' ') ?? ''

test('the body of a cell is coloured as TypeScript', { skip: missing }, async () => {
  // The first line has a `}` followed by more text (the destructured parameters). The MDX
  // grammar alone then reads the cell as prose; this is the case our grammar adds.
  const lines = await tokenize(
    [
      '<D3 alt="A test.">',
      '{(d3, { width, height }) => {',
      '  const label: string = "text" // a comment',
      '  return d3.create("svg").node()',
      '}}',
      '</D3>',
      '',
      '## A heading',
    ].join('\n'),
  )

  assert.match(scopesOf(lines, 2, 'const'), /storage\.type\.tsx/)
  assert.match(scopesOf(lines, 2, 'string'), /support\.type\.primitive\.tsx/)
  assert.match(scopesOf(lines, 2, 'text'), /string\.quoted\.double\.tsx/)
  assert.match(scopesOf(lines, 2, ' a comment'), /comment\.line\.double-slash\.tsx/)
  assert.match(scopesOf(lines, 3, 'return'), /keyword\.control\.flow\.tsx/)
  assert.match(scopesOf(lines, 3, 'create'), /entity\.name\.function\.tsx/)
  // The cell ends where it should: what follows is Markdown again.
  assert.match(scopesOf(lines, 7, 'A heading'), /markup\.heading/)
})

test('prose that starts with a brace stays prose', { skip: missing }, async () => {
  const lines = await tokenize(['{count} items are shown, and more', 'text follows on the next line.'].join('\n'))

  assert.match(scopesOf(lines, 0, 'count'), /meta\.embedded\.tsx/)
  assert.doesNotMatch(scopesOf(lines, 1, 'text follows on the next line.'), /meta\.embedded/)
})
