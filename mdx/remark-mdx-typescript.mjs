import { tsPlugin } from '@sveltejs/acorn-typescript'
import { Parser } from 'acorn'
import remarkMdx from 'remark-mdx'

// Use Svelte's maintained Acorn extension for TSX parsing in both pipelines.
export const typescriptParser = Parser.extend(tsPlugin({ jsx: true }))

const typeFields = new Set([
  'typeAnnotation',
  'returnType',
  'typeParameters',
  'typeArguments',
  'superTypeParameters',
  'superTypeArguments',
  'implements',
  'accessibility',
  'abstract',
  'readonly',
  'override',
  'definite',
])
const typeDeclarations = new Set([
  'TSTypeAliasDeclaration',
  'TSInterfaceDeclaration',
  'TSDeclareFunction',
  'TSIndexSignature',
])
const assertions = new Set([
  'TSAsExpression',
  'TSSatisfiesExpression',
  'TSNonNullExpression',
  'TSTypeAssertion',
  'TSInstantiationExpression',
])

/** Erase type-only syntax before MDX's JavaScript scope analysis/code generator. */
function erase(node, file) {
  if (!node || typeof node !== 'object') return node
  if (Array.isArray(node))
    return node.flatMap((child) => {
      const result = erase(child, file)
      return result === null && child !== null ? [] : [result]
    })
  if (typeDeclarations.has(node.type) || node.declare) return null
  if (assertions.has(node.type)) return erase(node.expression, file)
  if (node.decorators?.length)
    file.fail('Decorators require runtime transformation. Move them to an imported .ts/.tsx module.')
  if (node.type === 'MethodDefinition' && node.abstract) return null
  if (node.type?.startsWith('TS')) {
    file.fail(
      `TypeScript syntax ${node.type} requires runtime transformation. Move it to an imported .ts/.tsx module.`,
      {
        place: node.loc && { line: node.loc.start.line, column: node.loc.start.column + 1 },
        source: 'mdx-typescript',
        ruleId: 'runtime-typescript',
      },
    )
  }
  if (node.importKind === 'type' || node.exportKind === 'type') return null
  const hadSpecifiers = node.specifiers?.length > 0
  for (const key of Object.keys(node)) {
    if (typeFields.has(key)) delete node[key]
    else if (key !== 'loc' && key !== 'range') node[key] = erase(node[key], file)
  }
  if (node.type === 'ExportNamedDeclaration' && !node.declaration && !node.specifiers?.length) return null
  if (node.type === 'ImportDeclaration' && hadSpecifiers && !node.specifiers.length) return null
  // A TS `this` parameter describes the receiver; it is not a runtime argument.
  if (node.params?.[0]?.type === 'Identifier' && node.params[0].name === 'this') node.params.shift()
  return node
}

export default function remarkMdxTypescript() {
  remarkMdx.call(this, { acorn: typescriptParser })
  return (tree, file) => {
    function visit(node) {
      if (!node || typeof node !== 'object') return
      if (node.data?.estree) node.data.estree = erase(node.data.estree, file)
      if (node.children) node.children.forEach(visit)
      if (node.attributes) node.attributes.forEach(visit)
      if (node.value && typeof node.value === 'object') visit(node.value)
    }
    visit(tree)
  }
}
