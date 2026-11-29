const vscode = require('vscode')
const path = require('node:path')
const { createRequire } = require('node:module')
const clients = []

exports.activate = async context => {
  const workspaceClients = new Map()
  // Reuse the stock MDX editing rules, without registering for its language ID.
  // Its tsserver plugin handles `mdx` even with mdx.server.enable disabled.
  const mdx = vscode.extensions.getExtension('unifiedjs.vscode-mdx')
  if (mdx) {
    const configuration = require(path.join(mdx.extensionPath, 'language-configuration.json'))
    const pairs = values => values?.map(pair => Array.isArray(pair) ? { open: pair[0], close: pair[1] } : pair)
    context.subscriptions.push(vscode.languages.setLanguageConfiguration('mdx-typescript', {
      comments: configuration.comments,
      brackets: configuration.brackets,
      autoClosingPairs: pairs(configuration.autoClosingPairs),
      surroundingPairs: pairs(configuration.surroundingPairs),
      folding: {
        offSide: configuration.folding?.offSide,
      },
    }))
  }
  for (const folder of vscode.workspace.workspaceFolders || []) {
    const server = vscode.workspace.getConfiguration('zaneMdx', folder.uri).get('server')
    if (!server) continue
    const requireWorkspace = createRequire(path.join(folder.uri.fsPath, 'package.json'))
    const { LanguageClient, TransportKind } = requireWorkspace('vscode-languageclient/node')
    const client = new LanguageClient('mdx-typescript', 'MDX TypeScript', {
      module: path.resolve(folder.uri.fsPath, server),
      transport: TransportKind.ipc,
    }, {
      workspaceFolder: folder,
      documentSelector: [{ language: 'mdx-typescript', scheme: 'file', pattern: new vscode.RelativePattern(folder, '**/*.mdx') }],
      initializationOptions: {
        typescript: { enabled: true, tsdk: path.dirname(requireWorkspace.resolve('typescript')) },
      },
    })
    clients.push(client)
    context.subscriptions.push(client)
    await client.start()
    workspaceClients.set(folder.uri.toString(), client)
  }

  // Restored tabs retain their saved `mdx` mode across reloads, even when
  // files.associations now selects mdx-typescript. Adopt those open documents
  // as well as newly opened ones in workspaces running our server.
  async function adoptDocument(document) {
    if (document.uri.scheme !== 'file' || document.languageId !== 'mdx' || !/\.mdx$/i.test(document.uri.path)) return
    const folder = vscode.workspace.getWorkspaceFolder(document.uri)
    const client = folder && workspaceClients.get(folder.uri.toString())
    if (!client) return
    await vscode.languages.setTextDocumentLanguage(document, 'mdx-typescript')
    client.outputChannel.appendLine(`Using MDX (TypeScript) for ${document.uri.fsPath}`)
  }
  context.subscriptions.push(vscode.workspace.onDidOpenTextDocument(document => {
    void adoptDocument(document).catch(error => console.error('Could not switch MDX language mode:', error))
  }))
  await Promise.all(vscode.workspace.textDocuments.map(adoptDocument))
}

exports.deactivate = () => Promise.all(clients.map(client => client.stop()))
