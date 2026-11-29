// Start this project's MDX language server and talk to it the way VS Code does.
// Used by check.mjs (type-check the articles) and tests/mdx-editor.test.mjs.

import { spawn } from 'node:child_process'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { createMessageConnection, StreamMessageReader, StreamMessageWriter } from 'vscode-jsonrpc/node'

const root = fileURLToPath(new URL('../../', import.meta.url))

/** Returns `{ open, change, diagnostics, completions, close }` for a running server. */
export async function startServer() {
  const child = spawn(process.execPath, [path.join(root, 'mdx/editor/language-server.mjs'), '--stdio'], {
    cwd: root,
    stdio: ['pipe', 'pipe', 'inherit'],
  })
  const connection = createMessageConnection(
    new StreamMessageReader(child.stdout),
    new StreamMessageWriter(child.stdin),
  )
  // Requests the server sends to its editor. There is nothing to configure here.
  connection.onRequest('workspace/configuration', ({ items }) => items.map(() => null))
  connection.onRequest('client/registerCapability', () => null)
  connection.onRequest('workspace/diagnostic/refresh', () => null)
  connection.listen()

  await connection.sendRequest('initialize', {
    processId: process.pid,
    rootUri: pathToFileURL(root).href,
    workspaceFolders: [{ uri: pathToFileURL(root).href, name: 'article' }],
    initializationOptions: { typescript: { enabled: true, tsdk: path.join(root, 'node_modules/typescript/lib') } },
    capabilities: {
      workspace: { configuration: true },
      textDocument: {
        diagnostic: {},
        completion: { completionItem: { snippetSupport: true, insertReplaceSupport: true } },
      },
    },
  })
  connection.sendNotification('initialized', {})

  const uriOf = (file) => pathToFileURL(path.resolve(root, file)).href
  const versions = new Map()

  return {
    /** Show the server a document. `file` is relative to the project; it need not exist on disk. */
    open(file, text) {
      versions.set(file, 1)
      connection.sendNotification('textDocument/didOpen', {
        textDocument: { uri: uriOf(file), languageId: 'mdx-typescript', version: 1, text },
      })
    },
    change(file, text) {
      const version = versions.get(file) + 1
      versions.set(file, version)
      connection.sendNotification('textDocument/didChange', {
        textDocument: { uri: uriOf(file), version },
        contentChanges: [{ text }],
      })
    },
    /** The problems the editor would underline in `file`. */
    async diagnostics(file) {
      const report = await connection.sendRequest('textDocument/diagnostic', { textDocument: { uri: uriOf(file) } })
      return report.items
    },
    /** The names offered at a position (both zero-based, as in the protocol). */
    async completions(file, line, character) {
      const result = await connection.sendRequest('textDocument/completion', {
        textDocument: { uri: uriOf(file) },
        position: { line, character },
      })
      return (result.items ?? result).map((item) => item.label)
    },
    /** Any other request about a position in a file, e.g. 'textDocument/hover'. */
    request(method, file, line, character, extra = {}) {
      return connection.sendRequest(method, {
        textDocument: { uri: uriOf(file) },
        position: { line, character },
        ...extra,
      })
    },
    async close() {
      await connection.sendRequest('shutdown')
      connection.sendNotification('exit')
      connection.dispose()
      child.kill()
    },
  }
}
