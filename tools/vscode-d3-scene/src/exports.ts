// The names a TypeScript module exports, found by reading its text.
//
// A d3 fence may only import names its module exports, so the editor needs that list for
// completion, for the "not exported" underline and for go-to-definition. The TypeScript compiler
// could answer exactly, but it is large to bundle and hard to follow, so this reads the forms a
// block file actually uses, at the top level of the file:
//
//   export function demoDots(…)          export async function, export function* too
//   export const demoBars = …            let and var too
//   export class DemoThing …
//   export { a, b as c }                 with or without `from "./elsewhere"`
//
// Not followed: `export * from "./other"` (the names live in another file), and more than one
// name in a single declaration (`export const a = 1, b = 2` gives only `a`). Types and interfaces
// are left out on purpose: a block is a value, so a type can never be one.

/** One exported name, and where it is written in the module's text (offsets into the source). */
export interface ExportedName {
  name: string;
  start: number;
  end: number;
}

// A declaration: `export`, maybe some modifiers, a keyword, then the name.
const DECLARATION =
  /\bexport\s+(?:declare\s+)?(?:async\s+)?(?:abstract\s+)?(?:function\s*\*?|const|let|var|class)\s*([A-Za-z_$][\w$]*)/g;

// A list: `export { a, b as c }`. `export type { … }` does not match, which is what we want.
const LIST = /\bexport\s*\{([^}]*)\}/g;

// One entry of a list: an optional `type` marker, a name, and an optional `as` name.
const LIST_ENTRY = /^(type\s+)?([A-Za-z_$][\w$]*)(?:\s+as\s+([A-Za-z_$][\w$]*))?$/;

/** Every name a module's source exports at its top level, in the order they are written. */
export function exportedNames(source: string): ExportedName[] {
  // Comments and strings are blanked out first, so `// export const x` or "export class Y" in a
  // string is not mistaken for an export. Blanking keeps every offset where it was.
  const code = blankCommentsAndStrings(source);
  const topLevel = topLevelTest(code);
  const found: ExportedName[] = [];

  for (const match of code.matchAll(DECLARATION)) {
    const name = match[1] ?? "";
    if (!topLevel(match.index)) continue;
    const start = match.index + match[0].length - name.length;
    found.push({ name, start, end: start + name.length });
  }

  for (const match of code.matchAll(LIST)) {
    if (!topLevel(match.index)) continue;
    // Walk the entries, keeping track of where each one starts in the source.
    let at = match.index + match[0].indexOf("{") + 1;
    for (const raw of (match[1] ?? "").split(",")) {
      const entry = raw.trim();
      const entryStart = at + raw.indexOf(entry);
      at += raw.length + 1;
      const parts = LIST_ENTRY.exec(entry);
      if (!parts || parts[1]) continue; // not a plain name, or a type
      // In `a as c` the module exports `c`; the name to point at is the last one written.
      const name = parts[3] ?? parts[2] ?? "";
      if (name === "default") continue; // a default export cannot be imported between braces
      const start = entryStart + entry.lastIndexOf(name);
      found.push({ name, start, end: start + name.length });
    }
  }

  return found.sort((a, b) => a.start - b.start);
}

/**
 * The source with every comment and the inside of every string, template and regular expression
 * replaced by spaces (newlines are kept). The length and every offset stay the same.
 */
export function blankCommentsAndStrings(source: string): string {
  const out = source.split("");
  const blank = (from: number, to: number) => {
    for (let i = from; i < to; i++) if (out[i] !== "\n") out[i] = " ";
  };

  let i = 0;
  while (i < source.length) {
    const char = source[i];
    const next = source[i + 1];
    if (char === "/" && next === "/") {
      const end = source.indexOf("\n", i);
      const stop = end === -1 ? source.length : end;
      blank(i, stop);
      i = stop;
    } else if (char === "/" && next === "*") {
      const end = source.indexOf("*/", i + 2);
      const stop = end === -1 ? source.length : end + 2;
      blank(i, stop);
      i = stop;
    } else if (
      char === '"' ||
      char === "'" ||
      char === "`" ||
      (char === "/" && startsRegex(source, i))
    ) {
      // Skip to the matching closing character, stepping over backslash escapes. A template's
      // `${…}` parts are treated as part of the string: good enough here, since what matters is
      // that nothing inside a string is read as code, and a template holding another template
      // inside `${…}` is rare at the top level of a block file.
      let j = i + 1;
      while (j < source.length && source[j] !== char) {
        if (source[j] === "\\") j++;
        else if (source[j] === "\n" && char !== "`") break; // an unclosed string ends at the line
        j++;
      }
      blank(i + 1, j);
      i = j + 1;
    } else {
      i++;
    }
  }
  return out.join("");
}

/**
 * Whether the `/` at `at` starts a regular expression rather than being a division. The usual
 * rule of thumb: it is a regular expression when the code before it cannot end a value, as after
 * `(`, `=`, `,` or at the start of the file.
 */
function startsRegex(source: string, at: number): boolean {
  const before = source.slice(0, at).trimEnd();
  return before === "" || "(,=:[!&|?{};+-*%<>~^".includes(before.at(-1) ?? "");
}

/** A test of whether an offset is at the top level of the file, outside every `{ }`. */
function topLevelTest(code: string): (offset: number) => boolean {
  // How many braces are open at each offset, counted once.
  const depth: number[] = [];
  let open = 0;
  for (let i = 0; i < code.length; i++) {
    depth.push(open);
    if (code[i] === "{") open++;
    else if (code[i] === "}") open--;
  }
  return (offset) => depth[offset] === 0;
}
