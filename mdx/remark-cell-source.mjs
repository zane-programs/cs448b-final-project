/**
 * `<D3 showSource …>` gets a "View source" disclosure under it.
 *
 * This copies the cell's own code, as written in the MDX file, into a fenced code block inside a
 * <CellSource> placed right after the cell. The code block then goes through the same
 * highlighting as every other code block in the article.
 */
export default function remarkCellSource() {
  return (tree, file) => {
    const text = String(file.value)

    function visit(node) {
      if (!node.children) return
      node.children = node.children.flatMap((child) => {
        visit(child)
        const wantsSource =
          child.type === 'mdxJsxFlowElement' &&
          child.name === 'D3' &&
          child.attributes.some((attribute) => attribute.name === 'showSource')
        const callback = wantsSource && child.children.find((part) => part.type === 'mdxFlowExpression')
        if (!callback?.position) return [child]

        // Take the code from the file itself, between the cell's outer braces. (MDX's own copy
        // of it has had some of its indentation removed.)
        const { start, end } = callback.position
        const source = text.slice(start.offset + 1, end.offset - 1)
        // Each later line loses the indentation of the line the cell starts on.
        const indent = start.column - 1
        const lines = source
          .trim()
          .split('\n')
          .map((line, index) => {
            if (index === 0) return line
            const leading = line.match(/^ */)[0].length
            return line.slice(Math.min(indent, leading))
          })

        return [
          child,
          {
            type: 'mdxJsxFlowElement',
            name: 'CellSource',
            attributes: [],
            children: [{ type: 'code', lang: 'tsx', value: lines.join('\n') }],
          },
        ]
      })
    }
    visit(tree)
  }
}
