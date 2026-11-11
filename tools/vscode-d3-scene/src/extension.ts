// The VS Code side of the d3 fence helpers: the only file that talks to VS Code.
//
// Each provider asks the pure modules what the cursor is on (cursor.ts), which file a path names
// (resolve.ts), what that file exports (exports.ts) and what is wrong (diagnose.ts), and turns the
// answer into VS Code's types. Highlighting needs no code: it is the grammar in syntaxes/.

import * as fs from "node:fs";
import * as vscode from "vscode";
import { completionContext, targetAt } from "./cursor";
import { type Files, fenceProblems } from "./diagnose";
import { exportedNames } from "./exports";
import { pathCompletions, resolveModule } from "./resolve";

// Markdown files on disk. Files in other places (a remote workspace, an unsaved buffer) have no
// folder to resolve a relative path against with node:fs.
const MARKDOWN: vscode.DocumentSelector = { language: "markdown", scheme: "file" };

// How the pure modules reach files. A block file open in the editor is read from the editor, so
// unsaved changes count; any other file is read from disk.
const files: Files = {
  isFile: (path) => fs.statSync(path, { throwIfNoEntry: false })?.isFile() ?? false,
  read: (path) =>
    vscode.workspace.textDocuments.find((d) => d.uri.fsPath === path)?.getText() ??
    fs.readFileSync(path, "utf8"),
};

/** Called by VS Code the first time a Markdown file is opened. */
export function activate(context: vscode.ExtensionContext): void {
  const diagnostics = vscode.languages.createDiagnosticCollection("d3 fences");
  context.subscriptions.push(diagnostics);

  // Recheck one Markdown document and replace its underlines.
  const check = (document: vscode.TextDocument) => {
    if (document.languageId !== "markdown" || document.uri.scheme !== "file") return;
    const problems = fenceProblems(document.uri.fsPath, document.getText(), files);
    diagnostics.set(
      document.uri,
      problems.map(
        (problem) =>
          new vscode.Diagnostic(
            rangeOf(document, problem.start, problem.end),
            problem.message,
            vscode.DiagnosticSeverity.Error,
          ),
      ),
    );
  };
  // A block file changed, so any open Markdown document may have gained or lost a problem.
  const checkAll = () => {
    for (const document of vscode.workspace.textDocuments) check(document);
  };

  vscode.workspace.textDocuments.forEach(check);
  const watcher = vscode.workspace.createFileSystemWatcher("**/*.{ts,tsx}");
  context.subscriptions.push(
    vscode.workspace.onDidOpenTextDocument(check),
    vscode.workspace.onDidCloseTextDocument((document) => diagnostics.delete(document.uri)),
    // Typing in a Markdown file rechecks it; typing in a block file (saved or not) rechecks all.
    vscode.workspace.onDidChangeTextDocument(({ document }) => {
      if (document.languageId === "markdown") check(document);
      else if (isModule(document)) checkAll();
    }),
    // A block file created, deleted or changed outside the editor.
    watcher,
    watcher.onDidCreate(checkAll),
    watcher.onDidDelete(checkAll),
    watcher.onDidChange(checkAll),
  );

  context.subscriptions.push(
    vscode.languages.registerCompletionItemProvider(
      MARKDOWN,
      { provideCompletionItems: complete },
      '"',
      "'",
      "/",
      "{",
      ",",
    ),
    vscode.languages.registerDefinitionProvider(MARKDOWN, { provideDefinition: define }),
  );
}

/** Completion: paths between the quotes, exported names between the braces. */
function complete(
  document: vscode.TextDocument,
  position: vscode.Position,
): vscode.CompletionItem[] {
  const offset = document.offsetAt(position);
  const context = completionContext(document.getText(), offset);
  const markdownFile = document.uri.fsPath;

  if (context.kind === "path") {
    // Only the part after the last slash is replaced, so choosing a folder keeps what came before.
    const segmentStart = context.start + context.typed.lastIndexOf("/") + 1;
    const range = rangeOf(document, segmentStart, offset);
    return pathCompletions(markdownFile, context.typed, listFolder).map((completion) => {
      const item = new vscode.CompletionItem(
        completion.label,
        completion.isFolder ? vscode.CompletionItemKind.Folder : vscode.CompletionItemKind.File,
      );
      item.range = range;
      if (completion.isFolder) {
        // Add the slash and open the list again, to go straight on into the folder.
        item.insertText = `${completion.label}/`;
        item.command = { title: "Next part of the path", command: "editor.action.triggerSuggest" };
      }
      return item;
    });
  }

  if (context.kind === "names" && context.path !== null) {
    const path = context.path;
    const file = resolveModule(markdownFile, path, files.isFile);
    if (!file) return [];
    const range = rangeOf(document, context.start, offset);
    return exportedNames(files.read(file)).map((exported) => {
      const item = new vscode.CompletionItem(exported.name, vscode.CompletionItemKind.Function);
      item.range = range;
      item.detail = path;
      return item;
    });
  }

  return [];
}

/** Go to definition: from a name to its export, from the path to the file. */
async function define(
  document: vscode.TextDocument,
  position: vscode.Position,
): Promise<vscode.Location | null> {
  const target = targetAt(document.getText(), document.offsetAt(position));
  if (!target?.fence.path) return null;
  const file = resolveModule(document.uri.fsPath, target.fence.path.text, files.isFile);
  if (!file) return null;
  const uri = vscode.Uri.file(file);

  if (target.kind === "path") return new vscode.Location(uri, new vscode.Position(0, 0));

  const exported = exportedNames(files.read(file)).find((e) => e.name === target.span.text);
  if (!exported) return null;
  // Opening the document turns the export's offset into a line and column.
  const module = await vscode.workspace.openTextDocument(uri);
  return new vscode.Location(uri, rangeOf(module, exported.start, exported.end));
}

function listFolder(path: string) {
  try {
    return fs
      .readdirSync(path, { withFileTypes: true })
      .map((entry) => ({ name: entry.name, isFolder: entry.isDirectory() }));
  } catch {
    return []; // the folder typed so far does not exist (yet)
  }
}

function isModule(document: vscode.TextDocument): boolean {
  return /\.tsx?$/.test(document.uri.fsPath);
}

function rangeOf(document: vscode.TextDocument, start: number, end: number): vscode.Range {
  return new vscode.Range(document.positionAt(start), document.positionAt(end));
}
