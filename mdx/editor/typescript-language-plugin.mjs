import { createMdxLanguagePlugin } from '@mdx-js/language-service'
import ts from 'typescript'

function containsTypes(node) {
  if (!node || typeof node !== 'object') return false
  if (node.type?.startsWith('TS') || node.importKind === 'type' || node.exportKind === 'type') return true
  return Object.entries(node).some(([key, value]) => key !== 'loc' && containsTypes(value))
}

/** Keep MDX Analyzer's source mappings, but type-check annotated documents as TSX. */
export function createTypedMdxLanguagePlugin(...options) {
  const plugin = createMdxLanguagePlugin(...options)
  const create = plugin.createVirtualCode
  const getServiceScript = plugin.typescript.getServiceScript
  plugin.createVirtualCode = (fileName, languageId, snapshot) => {
    // VS Code uses a distinct language ID to avoid the stock MDX tsserver
    // plugin. Internally, keep MDX Analyzer's existing parser and mappings.
    const root = create(fileName, languageId === 'mdx-typescript' ? 'mdx' : languageId, snapshot)
    if (!root?.ast || !containsTypes(root.ast)) return root
    const code = root.embeddedCodes[0]
    let text = code.snapshot.getText(0, code.snapshot.getLength())
    const edits = []
    // The upstream virtual document uses JSDoc for its generated scaffolding.
    // TSX needs equivalent native annotations. Only edit unmapped scaffolding;
    // every authored expression and its source span stays intact.
    function replaceGenerated(search, replacement) {
      for (let offset = text.indexOf(search); offset !== -1; offset = text.indexOf(search, offset + 1)) {
        const end = offset + search.length
        const mapped = code.mappings.some((mapping) =>
          mapping.generatedOffsets.some((start, i) => start < end && start + mapping.lengths[i] > offset),
        )
        if (!mapped) edits.push({ start: offset, end, text: replacement })
      }
    }
    const props = '{components?: {}}'
    replaceGenerated('function _createMdxContent(props)', `function _createMdxContent(props: ${props})`)
    replaceGenerated('function MDXContent(props)', `function MDXContent(props: ${props})`)
    replaceGenerated(
      '/** @type {0 extends 1 & MDXProvidedComponents ? {} : MDXProvidedComponents} */ ({})',
      '({} as MDXProvidedComponents)',
    )
    for (const edit of edits.sort((a, b) => b.start - a.start)) {
      text = text.slice(0, edit.start) + edit.text + text.slice(edit.end)
      const delta = edit.text.length - (edit.end - edit.start)
      for (const mapping of code.mappings) {
        mapping.generatedOffsets = mapping.generatedOffsets.map((offset) =>
          offset >= edit.end ? offset + delta : offset,
        )
      }
    }
    code.languageId = 'typescriptreact'
    code.snapshot = ts.ScriptSnapshot.fromString(text)
    return root
  }
  plugin.typescript.getServiceScript = (root) => {
    const service = getServiceScript(root)
    return service?.code.languageId === 'typescriptreact'
      ? { ...service, extension: '.tsx', scriptKind: ts.ScriptKind.TSX }
      : service
  }
  return plugin
}
