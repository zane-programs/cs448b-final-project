import { execFileSync } from 'node:child_process'
import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('../', import.meta.url))
const source = path.join(root, 'tools/mdx-typescript-vscode')
const pkg = JSON.parse(readFileSync(path.join(source, 'package.json'), 'utf8'))
const temporary = mkdtempSync(path.join(tmpdir(), 'mdx-typescript-vsix-'))
try {
  cpSync(source, path.join(temporary, 'extension'), { recursive: true })
  writeFileSync(
    path.join(temporary, '[Content_Types].xml'),
    `<?xml version="1.0"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="json" ContentType="application/json"/><Default Extension="cjs" ContentType="application/javascript"/><Default Extension="vsixmanifest" ContentType="text/xml"/></Types>`,
  )
  writeFileSync(
    path.join(temporary, 'extension.vsixmanifest'),
    `<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011"><Metadata><Identity Language="en-US" Id="${pkg.name}" Version="${pkg.version}" Publisher="${pkg.publisher}"/><DisplayName>${pkg.displayName}</DisplayName><Description xml:space="preserve">${pkg.description}</Description><Properties><Property Id="Microsoft.VisualStudio.Code.Engine" Value="${pkg.engines.vscode}"/><Property Id="Microsoft.VisualStudio.Code.ExtensionDependencies" Value="unifiedjs.vscode-mdx"/></Properties></Metadata><Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation><Dependencies/><Assets><Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/></Assets></PackageManifest>`,
  )
  const vsix = path.join(temporary, 'mdx-typescript.vsix')
  execFileSync('zip', ['-qr', vsix, 'extension', '[Content_Types].xml', 'extension.vsixmanifest'], { cwd: temporary })
  execFileSync('code', ['--install-extension', vsix, '--force'], { stdio: 'inherit' })
} finally {
  rmSync(temporary, { recursive: true, force: true })
}
