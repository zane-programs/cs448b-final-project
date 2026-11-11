// What is wrong with the d3 fences of a Markdown document, each with the exact text to underline.
//
// The same three mistakes fail the build (lib/markdown/compile.ts and Vite): a fence that is not
// one import, a path that names no file, and a name the file does not export. Here they are found
// as you type, instead of at the next build. File reads are passed in, so this is testable
// without an editor or a disk.

import { findFences } from "../../../lib/markdown/fence";
import { exportedNames } from "./exports";
import { resolveModule } from "./resolve";

/** One problem: offsets into the Markdown document, and the message to show there. */
export interface Problem {
  start: number;
  end: number;
  message: string;
}

/** How this module reaches files: "is this a file?" and "what does this file say?" */
export interface Files {
  isFile: (path: string) => boolean;
  read: (path: string) => string;
}

/** Every problem in the d3 fences of the Markdown file at `markdownFile`, whose text is `markdown`. */
export function fenceProblems(markdownFile: string, markdown: string, files: Files): Problem[] {
  const problems: Problem[] = [];
  for (const fence of findFences(markdown)) {
    // findFences leaves the path null exactly when it sets a problem; testing both tells the type
    // checker that the path is there below.
    if (fence.problem || !fence.path) {
      // Underline the body without its last newline, so the line with the closing backticks is
      // left alone.
      const { start, text } = fence.body;
      problems.push({
        start,
        end: start + text.trimEnd().length,
        message: fence.problem ?? "this fence has no path",
      });
      continue;
    }

    // A bare path such as "d3-scene/examples/demo-blocks" goes through the build's alias, which
    // this does not know about, so only relative paths are checked.
    if (!fence.path.text.startsWith("./") && !fence.path.text.startsWith("../")) continue;

    const file = resolveModule(markdownFile, fence.path.text, files.isFile);
    if (!file) {
      problems.push({
        start: fence.path.start,
        end: fence.path.end,
        message: `no file "${fence.path.text}" (.ts, .tsx or a folder with index.ts) relative to this file`,
      });
      continue;
    }

    const exported = new Set(exportedNames(files.read(file)).map((e) => e.name));
    for (const name of fence.names) {
      if (!exported.has(name.text)) {
        problems.push({
          start: name.start,
          end: name.end,
          message: `"${name.text}" is not exported by ${fence.path.text}`,
        });
      }
    }
  }
  return problems;
}
