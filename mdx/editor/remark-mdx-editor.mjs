import { LooseParser } from 'acorn-loose'
import remarkMdx from 'remark-mdx'
import { typescriptParser as parser } from '../remark-mdx-typescript.mjs'

/** Preserve MDX editor mappings while a member name is being typed after a dot. */
function parseExpressionAt(source, offset, options) {
  const comments = Array.isArray(options.onComment) ? options.onComment.length : undefined
  const tokens = Array.isArray(options.onToken) ? options.onToken.length : undefined
  try {
    return parser.parseExpressionAt(source, offset, options)
  } catch (error) {
    let insertion = error.pos
    while (insertion > offset && /\s/.test(source[insertion - 1])) insertion--
    if (source[insertion - 1] !== '.') throw error

    // Retry with a temporary member name. Strict parsing still requires balanced
    // braces, so an inner JS block cannot prematurely close an MDX expression.
    if (comments !== undefined) options.onComment.length = comments
    if (tokens !== undefined) options.onToken.length = tokens
    let expression
    try {
      expression = parser.parseExpressionAt(source.slice(0, insertion) + '_' + source.slice(insertion), offset, options)
    } catch {
      throw error
    }

    function restorePositions(node) {
      if (!node || typeof node !== 'object') return
      if (typeof node.start === 'number' && node.start > insertion) node.start--
      if (typeof node.end === 'number' && node.end > insertion) node.end--
      // Micromark recalculates loc and range from start/end after this parse.
      for (const [key, value] of Object.entries(node)) {
        if (key === 'loc' || key === 'range') continue
        if (Array.isArray(value)) value.forEach(restorePositions)
        else if (value && typeof value === 'object') restorePositions(value)
      }
    }
    restorePositions(expression)
    if (comments !== undefined) options.onComment.slice(comments).forEach(restorePositions)
    if (tokens !== undefined) options.onToken.slice(tokens).forEach(restorePositions)
    return expression
  }
}

// Editor-only syntax plugin: tsconfig loads it, while Next's compiler remains
// strict. Keep the MDX extension's tolerant import/export parser as well.
export default function remarkMdxEditor() {
  remarkMdx.call(this, {
    acorn: {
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
