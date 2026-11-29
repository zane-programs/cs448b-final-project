// The MDX parser the editor uses. It is listed in tsconfig.json ("mdx" → "plugins"); the build
// does not load it and stays strict.
//
// While you type, the code in a cell is usually unfinished at the cursor:
//
//     const svg = d3.create("svg")
//     svg.              ← typing here
//     return svg.node()
//
// A strict parser rejects the whole cell, and the editor then has nothing to offer: no
// completion, no hover, no types, anywhere in it. This parser repairs the unfinished spot for
// itself (it never changes the file) so the rest of the cell still makes sense to the editor.

import { LooseParser } from 'acorn-loose'
import remarkMdx from 'remark-mdx'
import { typescriptParser as parser } from '../remark-mdx-typescript.mjs'

/** Characters after which the code still expects a value: `x = `, `f(a, `, `a + `, `c ? `. */
const expectsValue = new Set('.=([,:?+-*/%|&!<>~^')

/**
 * Where a stand-in name might complete the code, given where the strict parser gave up.
 * Returns positions in `source`, most likely first.
 */
function repairPoints(source, start, errorAt) {
  const points = []

  // 1. Right where the code stops making sense, if what comes before is waiting for a value.
  //    `const x = ⌷` followed by `return …`: the parser trips on `return`.
  let before = errorAt
  while (before > start && /\s/.test(source[before - 1])) before--
  if (expectsValue.has(source[before - 1])) points.push(before)

  // 2. After a `.` that ends a line. `svg.⌷` followed by `return svg.node()` reads as
  //    `svg.return svg…`, so the parser trips a few words later than the real gap.
  //    Nearest to the error first.
  for (let index = Math.min(errorAt, source.length); index > start; index--) {
    if (source[index - 1] !== '.' || source[index - 2] === '.') continue // skip `...`
    const restOfLine = source.slice(index, source.indexOf('\n', index) === -1 ? undefined : source.indexOf('\n', index))
    if (restOfLine.trim() === '' && !points.includes(index)) points.push(index)
  }

  return points
}

/** Parse one `{…}` expression, repairing one unfinished spot if the strict parse fails. */
function parseExpressionAt(source, offset, options) {
  // Acorn appends to these lists as it goes; a failed attempt must not leave entries behind.
  const comments = Array.isArray(options.onComment) ? options.onComment.length : undefined
  const tokens = Array.isArray(options.onToken) ? options.onToken.length : undefined
  const forget = () => {
    if (comments !== undefined) options.onComment.length = comments
    if (tokens !== undefined) options.onToken.length = tokens
  }

  try {
    return parser.parseExpressionAt(source, offset, options)
  } catch (error) {
    for (const point of repairPoints(source, offset, error.pos)) {
      forget()
      let expression
      try {
        // `_` stands in for the name that has not been typed yet. Braces and brackets must
        // still balance, so a repair cannot make a cell swallow the text after it.
        expression = parser.parseExpressionAt(source.slice(0, point) + '_' + source.slice(point), offset, options)
      } catch {
        continue
      }

      // The parse saw one extra character. Move everything after it back by one, so every
      // position again refers to the real file. The stand-in itself ends up with no width.
      const restore = (node) => {
        if (!node || typeof node !== 'object') return
        if (typeof node.start === 'number' && node.start > point) node.start--
        if (typeof node.end === 'number' && node.end > point) node.end--
        for (const [key, value] of Object.entries(node)) {
          if (key === 'loc' || key === 'range') continue // recomputed from start and end later
          if (Array.isArray(value)) value.forEach(restore)
          else if (value && typeof value === 'object') restore(value)
        }
      }
      restore(expression)
      if (comments !== undefined) options.onComment.slice(comments).forEach(restore)
      if (tokens !== undefined) options.onToken.slice(tokens).forEach(restore)
      return expression
    }
    forget()
    throw error
  }
}

export default function remarkMdxEditor() {
  remarkMdx.call(this, {
    acorn: {
      // `import` and `export` lines: fall back to a parser that tolerates unfinished code.
      parse(source, options) {
        try {
          return parser.parse(source, options)
        } catch {
          return LooseParser.parse(source, options)
        }
      },
      parseExpressionAt,
    },
  })
}
