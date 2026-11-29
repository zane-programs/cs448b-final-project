/**
 * Let Markdown images point at files beside the article:
 *
 *     ![A description](./images/photo.jpg "An optional caption")
 *
 * A relative path is turned into an import, so the bundler copies the file into the site and
 * reports its width and height (the page then reserves the right space before the image loads).
 * The image is drawn by the <Figure> component. Absolute URLs (`/…`, `https://…`) are left alone.
 */
export default function remarkImages() {
  return (tree) => {
    const imports = []

    function importImage(url) {
      const name = `__image${imports.length}`
      imports.push({
        type: 'mdxjsEsm',
        value: `import ${name} from ${JSON.stringify(url)}`,
        data: {
          estree: {
            type: 'Program',
            sourceType: 'module',
            body: [
              {
                type: 'ImportDeclaration',
                specifiers: [{ type: 'ImportDefaultSpecifier', local: { type: 'Identifier', name } }],
                source: { type: 'Literal', value: url, raw: JSON.stringify(url) },
              },
            ],
          },
        },
      })
      return name
    }

    // <Figure src={__image0} alt="…" caption="…" /> as an MDX syntax-tree node.
    function figure(image, inline) {
      const name = importImage(image.url)
      const attributes = [
        {
          type: 'mdxJsxAttribute',
          name: 'src',
          value: {
            type: 'mdxJsxAttributeValueExpression',
            value: name,
            data: {
              estree: {
                type: 'Program',
                sourceType: 'module',
                body: [{ type: 'ExpressionStatement', expression: { type: 'Identifier', name } }],
              },
            },
          },
        },
        { type: 'mdxJsxAttribute', name: 'alt', value: image.alt ?? '' },
      ]
      if (image.title) attributes.push({ type: 'mdxJsxAttribute', name: 'caption', value: image.title })
      // An image in the middle of a sentence stays a bare <img>; a <figure> cannot go inside <p>.
      if (inline) attributes.push({ type: 'mdxJsxAttribute', name: 'inline', value: null })
      return {
        type: inline ? 'mdxJsxTextElement' : 'mdxJsxFlowElement',
        name: 'Figure',
        attributes,
        children: [],
      }
    }

    const isRelative = (node) => node.type === 'image' && /^\.\.?\//.test(node.url)

    function visit(node) {
      if (!node.children) return
      node.children = node.children.map((child) => {
        // A paragraph that holds nothing but one image becomes the figure itself.
        if (child.type === 'paragraph' && child.children.length === 1 && isRelative(child.children[0])) {
          return figure(child.children[0], false)
        }
        if (isRelative(child)) return figure(child, true)
        visit(child)
        return child
      })
    }

    visit(tree)
    tree.children.unshift(...imports)
  }
}
