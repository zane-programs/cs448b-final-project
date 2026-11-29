// "MDX TypeScript (workspace)": a small local VS Code extension.
//
// It gives .mdx files their own language mode, "MDX (TypeScript)", and for each workspace
// folder that names a language server in its settings ("zaneMdx.server") it runs that server
// for the folder's .mdx files. The server itself lives in the workspace (mdx/editor/ here), so
// editing the server needs only a window reload, not a reinstall of this extension.
//
// Why a separate language mode: the stock MDX extension attaches a TypeScript plugin to the
// "mdx" mode that checks MDX as plain JavaScript and cannot be switched off, so TypeScript
// written in MDX would be reported as an error (8010) alongside our server's answers.

const vscode = require('vscode')
const path = require('node:path')
const { createRequire } = require('node:module')

/** Running language clients, by workspace folder URI. Each entry also records its server path. */
const running = new Map()

exports.activate = async (context) => {
  // Reuse the stock MDX editing rules (comment style, bracket pairs, folding) for our mode.
  const mdx = vscode.extensions.getExtension('unifiedjs.vscode-mdx')
  if (mdx) {
    const configuration = require(path.join(mdx.extensionPath, 'language-configuration.json'))
    const pairs = (values) => values?.map((pair) => (Array.isArray(pair) ? { open: pair[0], close: pair[1] } : pair))
    context.subscriptions.push(
      vscode.languages.setLanguageConfiguration('mdx-typescript', {
        comments: configuration.comments,
        brackets: configuration.brackets,
        autoClosingPairs: pairs(configuration.autoClosingPairs),
        surroundingPairs: pairs(configuration.surroundingPairs),
        folding: { offSide: configuration.folding?.offSide },
      }),
    )
  }

  await syncServers()

  // Settings or folders can change while the window is open (a new .vscode/settings.json, a
  // folder added to the workspace). Start, stop or restart servers to match, without a reload.
  context.subscriptions.push(
    vscode.workspace.onDidChangeConfiguration((event) => {
      if (event.affectsConfiguration('zaneMdx')) void syncServers().catch(report)
    }),
    vscode.workspace.onDidChangeWorkspaceFolders(() => void syncServers().catch(report)),
    // A tab restored from an earlier session keeps its saved "mdx" mode even though
    // files.associations now says otherwise. Move such documents to our mode.
    vscode.workspace.onDidOpenTextDocument((document) => void adopt(document).catch(report)),
    { dispose: () => void stopAll() },
  )
}

exports.deactivate = () => stopAll()

function report(error) {
  console.error('MDX TypeScript:', error)
}

/** Make the running servers match the settings: one per folder that sets "zaneMdx.server". */
async function syncServers() {
  const folders = vscode.workspace.workspaceFolders || []
  const wanted = new Map()
  for (const folder of folders) {
    const server = vscode.workspace.getConfiguration('zaneMdx', folder.uri).get('server')
    if (server) wanted.set(folder.uri.toString(), { folder, server })
  }

  for (const [key, entry] of running) {
    if (wanted.get(key)?.server === entry.server) continue
    running.delete(key)
    await entry.client.stop()
  }

  for (const [key, { folder, server }] of wanted) {
    if (running.has(key)) continue
    // The client library and TypeScript come from the workspace's own node_modules, so the
    // server checks code with the same TypeScript version the project builds with.
    const requireWorkspace = createRequire(path.join(folder.uri.fsPath, 'package.json'))
    const { LanguageClient, TransportKind } = requireWorkspace('vscode-languageclient/node')
    const client = new LanguageClient(
      'mdx-typescript',
      'MDX TypeScript',
      { module: path.resolve(folder.uri.fsPath, server), transport: TransportKind.ipc },
      {
        workspaceFolder: folder,
        documentSelector: [
          { language: 'mdx-typescript', scheme: 'file', pattern: new vscode.RelativePattern(folder, '**/*.mdx') },
        ],
        initializationOptions: {
          typescript: { enabled: true, tsdk: path.dirname(requireWorkspace.resolve('typescript')) },
        },
      },
    )
    running.set(key, { client, server })
    await client.start()
  }

  await Promise.all(vscode.workspace.textDocuments.map(adopt))
}

async function stopAll() {
  const entries = [...running.values()]
  running.clear()
  await Promise.all(entries.map((entry) => entry.client.stop()))
}

/** Switch an open .mdx document from the stock "mdx" mode to ours, in folders we serve. */
async function adopt(document) {
  if (document.uri.scheme !== 'file' || document.languageId !== 'mdx' || !/\.mdx$/i.test(document.uri.path)) return
  const folder = vscode.workspace.getWorkspaceFolder(document.uri)
  const entry = folder && running.get(folder.uri.toString())
  if (!entry) return
  await vscode.languages.setTextDocumentLanguage(document, 'mdx-typescript')
  entry.client.outputChannel.appendLine(`Using MDX (TypeScript) for ${document.uri.fsPath}`)
}
