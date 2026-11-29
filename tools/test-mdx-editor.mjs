// Test the MDX editor support inside a real VS Code:   just test-editor
//
// This opens a separate VS Code window with an empty profile (your own settings, extensions and
// open windows are not touched), loads the local extension from tools/mdx-typescript-vscode
// and the stock MDX extension, runs tests/vscode/editor.test.cjs in it, and closes it.
//
// With `--screenshots <folder>` it also saves a picture of the screen at each step the test
// marks, which is how to check syntax colours: no API reports those.

import { execFileSync, spawn } from 'node:child_process'
import { cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('../', import.meta.url))
const shotsAt = process.argv.indexOf('--screenshots')
const screenshots = shotsAt === -1 ? undefined : path.resolve(process.argv[shotsAt + 1])
const temporary = mkdtempSync(path.join(tmpdir(), 'mdx-editor-test-'))

try {
  // The local extension depends on the stock MDX extension, so the test window needs a copy.
  const stock = execFileSync('code', ['--locate-extension', 'unifiedjs.vscode-mdx'], { encoding: 'utf8' }).trim()
  if (!path.isAbsolute(stock)) throw new Error('Install the MDX extension (unifiedjs.vscode-mdx) first.')
  const extensions = path.join(temporary, 'extensions')
  mkdirSync(extensions)
  cpSync(stock, path.join(extensions, path.basename(stock)), { recursive: true })

  const resultFile = path.join(temporary, 'result.json')
  const signals = path.join(temporary, 'signals')
  mkdirSync(signals)
  if (screenshots) mkdirSync(screenshots, { recursive: true })

  const editor = spawn(
    'code',
    [
      '--new-window',
      '--wait',
      '--skip-welcome',
      '--skip-release-notes',
      '--disable-workspace-trust',
      '--disable-updates',
      '--user-data-dir',
      path.join(temporary, 'profile'),
      '--extensions-dir',
      extensions,
      `--extensionDevelopmentPath=${path.join(root, 'tools/mdx-typescript-vscode')}`,
      `--extensionTestsPath=${path.join(root, 'tests/vscode/editor.test.cjs')}`,
      root,
    ],
    {
      stdio: 'inherit',
      env: { ...process.env, MDX_EDITOR_RESULT: resultFile, MDX_EDITOR_SIGNALS: screenshots ? signals : '' },
    },
  )
  const finished = new Promise((resolve) => editor.on('exit', resolve))
  const timeout = setTimeout(() => editor.kill(), 180000)

  // The test asks for a picture by writing <name>.ready; answer with <name>.done.
  let open = true
  finished.then(() => {
    open = false
  })
  const taken = new Set()
  while (open) {
    await new Promise((resolve) => setTimeout(resolve, 150))
    if (!screenshots) continue
    for (const name of ['highlight', 'completion', 'hover', 'prose']) {
      if (taken.has(name) || !existsSync(path.join(signals, `${name}.ready`))) continue
      taken.add(name)
      execFileSync('screencapture', ['-x', '-t', 'jpg', path.join(screenshots, `${name}.jpg`)])
      writeFileSync(path.join(signals, `${name}.done`), '')
    }
  }
  clearTimeout(timeout)

  if (!existsSync(resultFile)) throw new Error('VS Code closed without reporting a result.')
  const result = JSON.parse(readFileSync(resultFile, 'utf8'))
  for (const line of result.log) console.log(line)
  if (!result.ok) throw new Error(result.error)
  console.log('MDX editor support works in VS Code.')
} finally {
  rmSync(temporary, { recursive: true, force: true })
}
