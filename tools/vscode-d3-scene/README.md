# d3 fences in VS Code

A small VS Code extension for the Markdown explainers of `d3-scene` (`agents/d3-scene.md` §6).
In a Markdown file, a code fence whose language is `d3` holds one import of D3 blocks:

    ```d3 An optional caption
    import { demoDots } from "./demo-blocks"
    ```

The path is relative to the `.md` file and names a TypeScript module without its extension
(`./demo-blocks` is `demo-blocks.ts`; `.tsx` and a folder with `index.ts` also work). Inside such
a fence the extension gives:

- **Completion.** Between the quotes, the folders and `.ts`/`.tsx` files next to the explainer
  (shown without the extension); between the braces, the names that module exports. It works
  while the import is still half written.
- **Red underlines**, updated as you type in the explainer or in the block file: a fence that is
  not one import, a path that names no file, a name the file does not export. These are the
  mistakes that would otherwise fail the build.
- **Go to definition** (F12 or Cmd-click): on a name, the line that exports it; on the path, the
  file.
- **Highlighting** of the fence's body as TypeScript.

It reads fences with the same function the build uses (`lib/markdown/fence.ts`), so the editor
and the build agree on what a fence says.

## Install

```sh
just vscode-install
```

This installs the extension's own dependencies, builds `vscode-d3-scene.vsix` here, and runs
`code --install-extension` on it. `just vscode-build` does the first two steps only. Reload the
VS Code window afterwards. To remove it: Extensions view, `cs448b.vscode-d3-scene`, Uninstall.

## Files

| File                                | What it does                                                               |
| ----------------------------------- | -------------------------------------------------------------------------- |
| `src/extension.ts`                  | The only file that uses VS Code: registers the providers and watches files |
| `src/cursor.ts`                     | What the cursor is on in a fence: a path, the names, or nothing            |
| `src/resolve.ts`                    | Which file a path names; what to offer while a path is typed               |
| `src/exports.ts`                    | The names a module exports, read from its text                             |
| `src/diagnose.ts`                   | What is wrong with a document's fences, and where                          |
| `syntaxes/d3-fence.tmLanguage.json` | The grammar that highlights a fence's body as TypeScript                   |

The pure files are unit-tested in `tests/tools/vscode-d3-scene/` with the rest of the project
(`just test`).

## Limits

- **Exports are found by reading the module's text**, not with the TypeScript compiler (too large
  to bundle, and hard to read). It finds top-level `export function`, `export const|let|var`,
  `export class` and `export { a, b as c }`. It does not follow `export * from "./other"`, and
  from `export const a = 1, b = 2` it finds only `a`. Comments and strings are skipped; a template
  string with another template inside `${…}` can confuse it.
- **Only relative paths** (`./`, `../`) are checked. A path through the `d3-scene` alias is left
  alone.
- **A fence needs its closing line** before anything works in it, as in the build: until the
  closing backticks are written, the fence is not one.
- **Only Markdown files on disk** (not unsaved or remote ones), because paths are resolved
  against the file's folder.
