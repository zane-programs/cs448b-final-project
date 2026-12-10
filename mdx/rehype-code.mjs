import rehypeShiki from '@shikijs/rehype'
import { transformerMetaHighlight } from '@shikijs/transformers'
import { hastToHtml } from 'shiki'
import theme from './shiki-theme.mjs'

// Shiki keys this cache by language, fence options and source text. Most blocks are
// identical across saves. Bound it so a long writing session can discard old edits.
const recentBlocks = new Map()
const highlightCache = {
  get: (key) => recentBlocks.get(key),
  set(key, block) {
    if (recentBlocks.size >= 32) recentBlocks.delete(recentBlocks.keys().next().value)
    recentBlocks.set(key, block)
  },
}

/**
 * Highlight fenced code blocks at build time with Shiki. No highlighting code reaches the browser.
 *
 * After the language, a fence may carry:
 *
 *     ```ts {2,4-6}              highlight lines 2 and 4 to 6
 *     ```ts title="scales.ts"    show a file name above the block
 *     ```md wrap                 wrap long lines; the default is to scroll sideways
 */
export default function rehypeCode() {
  return rehypeShiki.call(this, {
    theme,
    cache: highlightCache,
    // Only these grammars are loaded. Add a language here before using it in a fence.
    langs: ['js', 'jsx', 'ts', 'tsx', 'md', 'mdx', 'json', 'css', 'html', 'bash', 'python', 'sql', 'r', 'yaml', 'diff'],
    defaultLanguage: 'text',
    fallbackLanguage: 'text',
    // Tells the transformers below which grammar scopes each token has.
    includeExplanation: 'scopeName',
    // Shiki normally gives up on a line after 500 ms. On a busy machine that would change what
    // the build produces, so there is no time limit here.
    tokenizeTimeLimit: 0,
    transformers: [transformerMetaHighlight(), fenceOptions, markdownInlineCode],
  })
}

/** Copy `title="…"` and `wrap` from the fence onto the <pre>, for CodeBlock.tsx and the CSS. */
const fenceOptions = {
  name: 'fence-options',
  pre(node) {
    // A long cell has thousands of static token spans. Emit one escaped HTML string
    // so Next needn't compile a separate React element for every token on every save.
    node.properties['data-code-html'] = hastToHtml({ type: 'root', children: node.children })
    node.children = []
    const meta = this.options.meta?.__raw ?? ''
    const title = meta.match(/title="([^"]*)"/)?.[1]
    if (title) node.properties['data-title'] = title
    if (/(^|\s)wrap(\s|$)/.test(meta)) node.properties['data-wrap'] = 'true'
    node.properties['data-language'] = this.options.lang
  },
}

/** In a Markdown sample, mark `inline code` so the CSS can tint its background, as the blog does. */
const markdownInlineCode = {
  name: 'markdown-inline-code',
  span(node, _line, _column, _lineElement, token) {
    const scopes = token.explanation?.flatMap((part) => part.scopes.map((scope) => scope.scopeName)) ?? []
    if (scopes.some((scope) => scope.startsWith('markup.inline.raw'))) {
      this.addClassToHast(node, 'markdown-inline-code')
    }
  },
}
