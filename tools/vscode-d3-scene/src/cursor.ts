// What the cursor is on inside a d3 fence of a Markdown document.
//
// Fences are found with findFences from lib/markdown/fence.ts, the same function the build uses,
// so the editor and the build agree on where a fence is and what a finished one says.

import { type Fence, findFences, type Span } from "../../../lib/markdown/fence";

/** Where the cursor is, for completion. Offsets are into the whole Markdown document. */
export type CursorContext =
  | { kind: "none" }
  /** Between the quotes. `typed` runs from the opening quote to the cursor; `start` is its offset. */
  | { kind: "path"; typed: string; start: number }
  /**
   * Between the braces. `typed` is the part of a name before the cursor, `start` its offset, and
   * `path` the module path written further on, or null when it has not been written yet.
   */
  | { kind: "names"; typed: string; start: number; path: string | null };

/** What the cursor is on, for go-to-definition: one imported name, or the path. */
export type CursorTarget =
  | { kind: "name"; span: Span; fence: Fence }
  | { kind: "path"; span: Span; fence: Fence };

/** Where the cursor at `offset` is, for completion. */
export function completionContext(markdown: string, offset: number): CursorContext {
  const fence = fenceAt(markdown, offset);
  if (!fence) return { kind: "none" };

  // While the import is being typed it is usually not a whole import yet, so findFences reports a
  // problem and gives no names or path. So this does not use the parsed names at all: it reads
  // the text from the start of the fence's body to the cursor, which works the same for a
  // half-typed import and a finished one.
  const body = fence.body.text;
  const before = body.slice(0, offset - fence.body.start);

  // `from "./some/pa|`: an opening quote after `from`, and no closing quote yet.
  const path = /\bfrom\s*["']([^"'\n]*)$/.exec(before);
  if (path) {
    const typed = path[1] ?? "";
    return { kind: "path", typed, start: offset - typed.length };
  }

  // `import { demoDots, de|`: an opening brace after `import`, and no closing brace yet.
  if (/\bimport\s*\{[^}]*$/.test(before)) {
    const typed = /[\w$]*$/.exec(before)?.[0] ?? "";
    const written = /\bfrom\s*(["'])([^"'\n]*)\1/.exec(body);
    return { kind: "names", typed, start: offset - typed.length, path: written?.[2] ?? null };
  }

  return { kind: "none" };
}

/** The imported name or the path under the cursor, or null. Only a finished import has these. */
export function targetAt(markdown: string, offset: number): CursorTarget | null {
  const fence = fenceAt(markdown, offset);
  if (!fence) return null;
  const covers = (span: Span) => span.start <= offset && offset <= span.end;
  const name = fence.names.find(covers);
  if (name) return { kind: "name", span: name, fence };
  if (fence.path && covers(fence.path)) return { kind: "path", span: fence.path, fence };
  return null;
}

/** The fence whose body holds the offset (its end included, so a cursor at the very end counts). */
function fenceAt(markdown: string, offset: number): Fence | undefined {
  return findFences(markdown).find(
    (fence) => fence.body.start <= offset && offset <= fence.body.end,
  );
}
