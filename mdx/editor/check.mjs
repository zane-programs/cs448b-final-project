// Type-check every article, the same way the editor does:
//
//     node mdx/editor/check.mjs        (or: just check)
//
// `tsc` cannot read .mdx files, so this asks the MDX language server for each article's
// problems and prints the errors. It exits with a failure if there are any.

import { globSync, readFileSync } from 'node:fs'
import { startServer } from './client.mjs'

const files = globSync('content/**/*.mdx')
const server = await startServer()
let errors = 0

for (const file of files) {
  server.open(file, readFileSync(file, 'utf8'))
  for (const problem of await server.diagnostics(file)) {
    if (problem.severity !== 1) continue // 1 is "error"; warnings and hints are not failures
    errors++
    const { line, character } = problem.range.start
    console.error(`${file}:${line + 1}:${character + 1}  ${problem.message}`)
  }
}

await server.close()
console.log(errors === 0 ? `MDX: ${files.length} files, no type errors.` : `MDX: ${errors} type error(s).`)
process.exit(errors === 0 ? 0 : 1)
