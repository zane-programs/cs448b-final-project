// Turns a Markdown explainer into a JavaScript module, at build time (agents/d3-scene.md §6).
//
//   intro.md                                   the module this file writes for it
//   ---------------------------------------    ------------------------------------------------
//   ## Lorem ipsum                             import { explainer } from "d3-scene";
//                                              import { demoBars } from "./blocks";
//   Dolor sit at [the counter](#counter),      export default () => explainer(
//   with {{count}} rows.                         ["<h2>Lorem ipsum</h2><p>Dolor sit at <a href=…",
//                                                 "<h2>Second section</h2>…"],
//   ```d3                                        { demoBars },
//   import { demoBars } from "./blocks"        );
//   ```
//
//   ---
//
//   ## Second section
//
// The Markdown is parsed here, once, with the `marked` package; no Markdown parser is sent to the
// browser. Each fence's import becomes a real import of the module, so a wrong path or a name the
// file does not export fails the build.
//
// Runs in Node (the Vite plugin, vite.ts, calls it). The browser side is explainer.ts.

import { Marked, type Tokens } from "marked";
import { type Fence, findFences } from "./fence.ts";

/** A fence that could not be read, with the line it starts on. */
export class FenceError extends Error {
  readonly line: number;
  constructor(message: string, line: number) {
    super(message);
    this.line = line;
  }
}

/** The module source for one Markdown file. Throws a FenceError for a fence that is not an import. */
export function compileMarkdown(markdown: string): string {
  const fences = findFences(markdown);
  for (const fence of fences) {
    if (fence.problem) throw new FenceError(fence.problem, fence.line);
  }

  // The fences in the order marked meets them, which is the order findFences found them in.
  let next = 0;
  const marked = new Marked({
    renderer: {
      // A d3 fence becomes one <figure> per imported block; any other code block is left alone.
      code(token: Tokens.Code) {
        if (token.lang?.split(/\s+/)[0] !== "d3") return false;
        const fence = fences[next++];
        return fence ? figuresFor(fence) : false;
      },
    },
    extensions: [
      {
        // {{name}} in running text becomes a <span> that explainer.ts fills from the bound datum.
        name: "value",
        level: "inline",
        start: (source: string) => source.indexOf("{{"),
        tokenizer(source: string) {
          const match = /^\{\{\s*([A-Za-z_][\w-]*)\s*\}\}/.exec(source);
          return match ? { type: "value", raw: match[0], name: match[1] } : undefined;
        },
        renderer: (token) => `<span data-value="${token.name}"></span>`,
      },
    ],
  });

  // A line of --- splits the file into sections. Only at the top level: a rule inside a list or a
  // quote is an ordinary rule.
  const sections: string[] = [];
  let current: Tokens.Generic[] = [];
  const tokens = marked.lexer(markdown);
  for (const token of tokens) {
    if (token.type === "hr") {
      sections.push(marked.parser(current));
      current = [];
    } else {
      current.push(token);
    }
  }
  sections.push(marked.parser(current));

  // One import line per fence. Two fences may import the same block; the module needs it once.
  const imports = new Map<string, Set<string>>();
  for (const fence of fences) {
    const path = fence.path?.text ?? "";
    const names = imports.get(path) ?? new Set<string>();
    for (const name of fence.names) names.add(name.text);
    imports.set(path, names);
  }
  const blockNames = [...new Set([...imports.values()].flatMap((names) => [...names]))];

  return [
    `import { explainer } from "d3-scene";`,
    ...[...imports].map(
      ([path, names]) => `import { ${[...names].join(", ")} } from ${JSON.stringify(path)};`,
    ),
    `const sections = ${JSON.stringify(sections, null, 2)};`,
    `const blocks = { ${blockNames.join(", ")} };`,
    `export default () => explainer(sections, blocks);`,
    "",
  ].join("\n");
}

/** The HTML that stands where a fence was: a <figure> for each block, with the fence's caption. */
function figuresFor(fence: Fence): string {
  const caption = fence.caption ? `<figcaption>${escapeHtml(fence.caption)}</figcaption>` : "";
  return fence.names
    .map((name) => `<figure class="d3s-figure" data-block="${name.text}">${caption}</figure>\n`)
    .join("");
}

function escapeHtml(text: string): string {
  return text.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
}
