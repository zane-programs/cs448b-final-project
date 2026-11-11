// What a `d3` code fence in a Markdown explainer means (agents/d3-scene.md §6).
//
//   ```d3 A caption for the figure
//   import { demoBars } from "./blocks"
//   ```
//
// The fence holds one import statement. Each name it imports is a D3 block: a function, exported
// from the TypeScript file the path names, that draws into a <figure> where the fence was.
//
// This file is the one place that reads fences. The build (compile.ts) and the editor plugin
// (tools/vscode-d3-scene/) both call it, so they cannot disagree about what a fence says. It is
// plain string handling: no DOM, no Node, no dependencies.

/** A piece of the fence's text and where it is, as offsets into the whole Markdown source. */
export interface Span {
  text: string;
  start: number;
  end: number;
}

/** One `d3` fence, read. */
export interface Fence {
  /** The offset of the fence's opening backticks, and the line they are on (first line is 1). */
  start: number;
  line: number;
  /** The text after `d3` on the opening line: the figure's caption. May be empty. */
  caption: string;
  /** Everything between the opening and the closing line. */
  body: Span;
  /** The exported names the fence imports, in order. Empty when `problem` is set. */
  names: Span[];
  /** The module the names come from, as written between the quotes. Null when `problem` is set. */
  path: Span | null;
  /** Why the body could not be read as an import, in words for the author; null when it could. */
  problem: string | null;
}

// An opening line of at least three backticks and the word d3, the body, and a closing line of
// backticks. `m` lets ^ and $ match at line ends; [\s\S] matches any character, newlines included.
const FENCE = /^(`{3,})d3\b([^\n]*)\n([\s\S]*?)^\1`*[ \t]*$/gm;

// import { a, b } from "./file"   (a trailing semicolon and either kind of quote are fine)
const IMPORT = /^\s*import\s*\{([^}]*)\}\s*from\s*(["'])([^"'\n]*)\2\s*;?\s*$/;

/** Every `d3` fence in a Markdown source, in order. */
export function findFences(markdown: string): Fence[] {
  const fences: Fence[] = [];
  for (const match of markdown.matchAll(FENCE)) {
    const [, ticks = "", afterLang = "", body = ""] = match;
    const start = match.index;
    const bodyStart = start + ticks.length + "d3".length + afterLang.length + 1;
    const fence: Fence = {
      start,
      line: markdown.slice(0, start).split("\n").length,
      caption: afterLang.trim(),
      body: { text: body, start: bodyStart, end: bodyStart + body.length },
      names: [],
      path: null,
      problem: null,
    };
    readImport(fence);
    fences.push(fence);
  }
  return fences;
}

/** Fills in `names` and `path` from the fence's body, or `problem` if it is not one import. */
function readImport(fence: Fence): void {
  const { text, start } = fence.body;
  const match = IMPORT.exec(text);
  if (!match) {
    fence.problem = 'a d3 fence holds one import, for example: import { myBlock } from "./blocks"';
    return;
  }
  const [, list = "", , path = ""] = match;

  // Where each name sits: search forward from the brace, so a name repeated in the path is not
  // mistaken for the import.
  let from = start + text.indexOf("{") + 1;
  for (const name of list.split(",").map((part) => part.trim())) {
    if (name === "") continue;
    if (!/^[A-Za-z_$][\w$]*$/.test(name)) {
      fence.problem = `"${name}" is not a name that can be imported (renaming with "as" is not supported)`;
      fence.names = [];
      return;
    }
    const at = start + text.indexOf(name, from - start);
    fence.names.push({ text: name, start: at, end: at + name.length });
    from = at + name.length;
  }
  if (fence.names.length === 0) {
    fence.problem = "the import names no block between its braces";
    return;
  }

  // The path ends where the statement's last quote is, and starts its own length before that.
  const pathAt = start + text.lastIndexOf(match[2] ?? '"') - path.length;
  fence.path = { text: path, start: pathAt, end: pathAt + path.length };
}
