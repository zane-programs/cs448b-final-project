// Markdown (including footnotes) produces HTML nodes. An explicit <a> in MDX
// keeps its JSX attributes, including spreads, which can override these defaults.
export default function rehypeLinkDefaults() {
  return function visit(node) {
    // a link to somewhere on this page such as a footnote stays in this tab
    if (node.type === 'element' && node.tagName === 'a' && String(node.properties.href ?? '').startsWith('#')) {
      return
    }
    if (node.type === 'element' && node.tagName === 'a') {
      node.properties.target ??= '_blank'
      node.properties.rel ??= ['noopener', 'noreferrer']
    } else if ((node.type === 'mdxJsxTextElement' || node.type === 'mdxJsxFlowElement') && node.name === 'a') {
      const defaults = { target: '_blank', rel: 'noopener noreferrer' }
      for (const [name, value] of Object.entries(defaults)) {
        if (!node.attributes.some((attr) => attr.name === name)) {
          node.attributes.unshift({ type: 'mdxJsxAttribute', name, value })
        }
      }
    }
    node.children?.forEach(visit)
  }
}
