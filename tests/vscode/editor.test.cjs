// Runs inside VS Code (see tools/test-mdx-editor.mjs). It opens a made-up article and checks
// what an author would see: the language mode, completions, hover text, errors and colours.

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vscode = require("vscode");

const log = [];
const note = (line) => log.push(line);

// The fixture. Line numbers below refer to this text (zero-based).
const fixture = `import { defineState } from "@/notebook/state"
import { items } from "../example/data"

export const year = defineState<number>(2020)

Some prose, then a cell.

<D3 alt="A test figure." height={200}>
{(d3, { width, height }) => {
  const svg = d3.create("svg").attr("viewBox", [0, 0, width, height])
  const labels: string[] = items.map((d) => d.label) // a comment
  year.setState("soon")
  svg.
  return svg.node()
}}
</D3>

<Fi
`;
const lines = fixture.split("\n");
const at = (needle, add = 0) => {
  const line = lines.findIndex((text) => text.includes(needle));
  return new vscode.Position(line, lines[line].indexOf(needle) + add);
};

const codeOf = (diagnostic) =>
  typeof diagnostic.code === "object" ? diagnostic.code.value : diagnostic.code;

async function until(what, check) {
  const deadline = Date.now() + 60000;
  for (;;) {
    const value = await check();
    if (value) return value;
    if (Date.now() > deadline) assert.fail(`Timed out waiting for ${what}`);
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
}

/** Ask the launcher for a screenshot named `name`, if it is taking any. */
async function picture(name) {
  const signals = process.env.MDX_EDITOR_SIGNALS;
  if (!signals) return;
  await new Promise((resolve) => setTimeout(resolve, 1500)); // let colours and popups settle
  fs.writeFileSync(path.join(signals, `${name}.ready`), "");
  await until(`the ${name} screenshot`, () => fs.existsSync(path.join(signals, `${name}.done`)));
}

const labelsOf = (list) =>
  list.items.map((item) => (typeof item.label === "string" ? item.label : item.label.label));

async function run() {
  const root = vscode.workspace.workspaceFolders[0].uri;
  const uri = vscode.Uri.joinPath(root, "content/article", `editor-test-${process.pid}.mdx`);
  await vscode.commands.executeCommand("workbench.action.closeAllEditors");
  await vscode.commands.executeCommand("workbench.action.closeSidebar");
  await vscode.commands.executeCommand("workbench.action.closePanel");

  try {
    // 1. Colours in a real article, with the language server's semantic colours applied.
    const example = await vscode.workspace.openTextDocument(
      vscode.Uri.joinPath(root, "content/example/index.mdx"),
    );
    const exampleEditor = await vscode.window.showTextDocument(example);
    assert.equal(
      example.languageId,
      "mdx-typescript",
      "an .mdx file opens in the MDX (TypeScript) mode",
    );
    const semantic = await until("semantic tokens", async () => {
      const tokens = await vscode.commands.executeCommand(
        "vscode.provideDocumentSemanticTokens",
        example.uri,
      );
      return tokens?.data.length ? tokens : undefined;
    });
    note(`semantic colouring: ${semantic.data.length / 5} tokens in the example article`);
    assert.deepEqual(
      vscode.languages
        .getDiagnostics(example.uri)
        .filter((d) => d.severity === vscode.DiagnosticSeverity.Error),
      [],
      "the example article has no errors",
    );
    const cellLine = example
      .getText()
      .split("\n")
      .findIndex((text) => text.startsWith("<D3"));
    exampleEditor.revealRange(
      new vscode.Range(cellLine, 0, cellLine + 30, 0),
      vscode.TextEditorRevealType.AtTop,
    );
    await picture("highlight");

    // 2. The fixture: errors in the right places, and only the expected ones.
    fs.writeFileSync(uri.fsPath, fixture);
    const document = await vscode.workspace.openTextDocument(uri);
    const editor = await vscode.window.showTextDocument(document);
    assert.equal(document.languageId, "mdx-typescript");

    // The unfinished `<Fi` makes the whole file unreadable, as it would while typing a tag.
    await until("the syntax error for the unfinished tag", () =>
      vscode.languages
        .getDiagnostics(uri)
        .some((d) => d.source === "MDX" || /MDX|tag|name/i.test(d.message)),
    );
    const snippetAtTag = await vscode.commands.executeCommand(
      "vscode.executeCompletionItemProvider",
      uri,
      at("<Fi", 3),
    );
    assert.ok(
      labelsOf(snippetAtTag).includes("<Figure"),
      "the <Figure snippet is offered while the tag is unfinished",
    );
    note("unfinished tag: the <Figure snippet is offered");

    // Remove the unfinished tag; the rest of the file can now be analysed.
    const whole = new vscode.Range(0, 0, document.lineCount, 0);
    const edit = new vscode.WorkspaceEdit();
    edit.replace(uri, whole, fixture.replace("\n<Fi\n", "\n"));
    await vscode.workspace.applyEdit(edit);

    const errors = await until("the type error", () => {
      const found = vscode.languages
        .getDiagnostics(uri)
        .filter((d) => d.severity === vscode.DiagnosticSeverity.Error);
      return found.some((d) => codeOf(d) === 2345) ? found : undefined;
    });
    const wrongType = errors.find((d) => codeOf(d) === 2345);
    assert.deepEqual(wrongType.range.start, at('"soon"'), 'the type error is underlined at "soon"');
    note(`type error: ${wrongType.message.split("\n")[0]}`);

    // 3. Completion in the middle of a cell, on a line that is not finished.
    const members = await vscode.commands.executeCommand(
      "vscode.executeCompletionItemProvider",
      uri,
      at("  svg.", 6),
    );
    for (const name of ["append", "attr", "selectAll", "transition"]) {
      assert.ok(
        labelsOf(members).includes(name),
        `svg.${name} is offered after an unfinished "svg."`,
      );
    }
    note(`completion after an unfinished "svg." mid-cell: ${members.items.length} names`);

    const api = await vscode.commands.executeCommand(
      "vscode.executeCompletionItemProvider",
      uri,
      at("d3.create", 3),
    );
    assert.ok(labelsOf(api).includes("scaleLinear") && labelsOf(api).includes("forceSimulation"));
    note(`completion after "d3.": ${api.items.length} names`);

    const props = await vscode.commands.executeCommand(
      "vscode.executeCompletionItemProvider",
      uri,
      at("<D3 alt", 4),
    );
    for (const name of ["caption", "watch", "interactive", "showSource"]) {
      assert.ok(
        labelsOf(props).some((label) => label.startsWith(name)),
        `the ${name} prop is offered on <D3>`,
      );
    }
    note("completion on <D3 …>: props offered");

    // 4. Hover and signature help.
    const hover = await vscode.commands.executeCommand(
      "vscode.executeHoverProvider",
      uri,
      at("width, height }", 1),
    );
    const hoverText = hover.flatMap((h) => h.contents.map((c) => c.value ?? c)).join("\n");
    assert.match(
      hoverText,
      /Width of the cell in CSS pixels/,
      "hover shows the documentation of the cell context",
    );
    note("hover on `width`: shows its documentation");

    const signature = await vscode.commands.executeCommand(
      "vscode.executeSignatureHelpProvider",
      uri,
      at('"viewBox"', 0),
      "(",
    );
    assert.ok(signature?.signatures.length > 0, "signature help appears inside .attr(…)");

    // 5. No leftovers from the stock MDX checker (it would report TypeScript syntax as 8010).
    await new Promise((resolve) => setTimeout(resolve, 3000));
    assert.ok(
      !vscode.languages.getDiagnostics(uri).some((d) => codeOf(d) === 8010),
      "no error 8010",
    );
    note("no duplicate JavaScript-only errors (8010)");

    // Pictures of the completion list and a hover, for a person to look at.
    editor.selection = new vscode.Selection(at("  svg.", 6), at("  svg.", 6));
    editor.revealRange(new vscode.Range(0, 0, 20, 0), vscode.TextEditorRevealType.AtTop);
    await vscode.commands.executeCommand("editor.action.triggerSuggest");
    await picture("completion");
    await vscode.commands.executeCommand("hideSuggestWidget");
    editor.selection = new vscode.Selection(at("d3.create", 4), at("d3.create", 4));
    await vscode.commands.executeCommand("editor.action.showHover");
    await picture("hover");
  } finally {
    await vscode.commands.executeCommand("workbench.action.closeAllEditors");
    fs.rmSync(uri.fsPath, { force: true });
  }
}

exports.run = async () => {
  try {
    await run();
    fs.writeFileSync(process.env.MDX_EDITOR_RESULT, JSON.stringify({ ok: true, log }));
  } catch (error) {
    fs.writeFileSync(
      process.env.MDX_EDITOR_RESULT,
      JSON.stringify({ ok: false, log, error: error.stack }),
    );
    throw error;
  }
};
