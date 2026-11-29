// Checks the editor support for MDX: the language server in mdx/editor/, which VS Code runs.
// Each test opens a small made-up article and asks the server what the editor would show.
//
//     node --test tests/*.test.mjs        (or: just test)

import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { startServer } from '../mdx/editor/client.mjs'

let server
before(async () => {
  server = await startServer()
})
after(() => server.close())

const errorsIn = async (file) => (await server.diagnostics(file)).filter((problem) => problem.severity === 1)

test('a cell completes the D3 API', async () => {
  const file = 'content/article/editor-test-completion.mdx'
  const source = '<D3 alt="A test.">{(d3) => d3.scaleLinear().node}</D3>'
  server.open(file, source)

  // The cursor is right after "d3." in the cell.
  const names = await server.completions(file, 0, source.indexOf('d3.scaleLinear') + 3)
  assert.ok(names.includes('scaleLinear'), 'd3.scaleLinear is offered')
  assert.ok(names.includes('forceSimulation'), 'd3.forceSimulation is offered')
})

test('a cell context completes its fields', async () => {
  const file = 'content/article/editor-test-context.mdx'
  const source = '<D3 alt="A test.">{(d3, context) => { context.width; return null }}</D3>'
  server.open(file, source)

  const names = await server.completions(file, 0, source.indexOf('context.width') + 'context.'.length)
  for (const field of ['width', 'height', 'signal', 'invalidation', 'reducedMotion']) {
    assert.ok(names.includes(field), `context.${field} is offered`)
  }
})

test('a cell without alt is an error', async () => {
  const file = 'content/article/editor-test-alt.mdx'
  server.open(file, '<D3>{(d3) => d3.create("svg").node()}</D3>')

  const errors = await errorsIn(file)
  assert.equal(errors.length, 1)
  assert.match(errors[0].message, /alt/)
})

test('TypeScript written inside MDX is checked, and the error points at the right place', async () => {
  const file = 'content/article/editor-test-types.mdx'
  const source = [
    'import { defineState } from "@/notebook/state"',
    '',
    'export const year = defineState<number>(2020)',
    '',
    '<D3 alt="A test.">{() => { year.setState("soon"); return null }}</D3>',
  ].join('\n')
  server.open(file, source)

  const errors = await errorsIn(file)
  assert.equal(errors.length, 1)
  // 2345: "Argument of type 'string' is not assignable to parameter of type …"
  assert.equal(errors[0].code, 2345)
  assert.deepEqual(errors[0].range.start, { line: 4, character: source.split('\n')[4].indexOf('"soon"') })

  // Fixing the mistake clears the error.
  server.change(file, source.replace('"soon"', '2021'))
  assert.deepEqual(await errorsIn(file), [])
})

test('completion works on an unfinished line in the middle of a cell', async () => {
  // While typing, the line at the cursor is incomplete and more code follows it. Each case is
  // the cell body up to the cursor; `return svg.node()` comes after it.
  const cases = {
    'svg.': 'attr',
    'const x = d3.': 'scaleLinear',
    'const x = ': 'svg',
    'svg.node()?.': 'getBoundingClientRect',
  }
  for (const [typed, expected] of Object.entries(cases)) {
    const file = `content/article/editor-test-unfinished-${Object.keys(cases).indexOf(typed)}.mdx`
    const source = [
      '<D3 alt="A test.">',
      '{(d3) => {',
      '  const svg = d3.create("svg")',
      `  ${typed}`,
      '  return svg.node()',
      '}}',
      '</D3>',
    ].join('\n')
    server.open(file, source)

    const names = await server.completions(file, 3, 2 + typed.length)
    assert.ok(names.includes(expected), `after "${typed}", ${expected} is offered`)
  }
})

test('hover shows documentation', async () => {
  const file = 'content/article/editor-test-hover.mdx'
  const source = '<D3 alt="A test.">{(d3, { reducedMotion }) => (reducedMotion ? null : null)}</D3>'
  server.open(file, source)

  const hover = await server.request('textDocument/hover', file, 0, source.indexOf('reducedMotion'))
  assert.match(hover.contents.value, /asked their system for less motion/)
})

test('components need no import, and their props are checked', async () => {
  const file = 'content/article/editor-test-components.mdx'
  server.open(file, '<Figure src="/a.png" alt="A test." width="enormous" />')

  const errors = await errorsIn(file)
  assert.equal(errors.length, 1)
  assert.match(errors[0].message, /enormous/)
})
