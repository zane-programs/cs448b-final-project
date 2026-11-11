// What the editor extension thinks the cursor is on inside a d3 fence
// (tools/vscode-d3-scene/src/cursor.ts). `|` in each example marks the cursor; it is removed
// before the text is read.

import { describe, expect, test } from "vitest";
import { completionContext, targetAt } from "../../../tools/vscode-d3-scene/src/cursor";

/** The Markdown with the `|` taken out, and the offset where it was. */
function at(withCursor: string): [string, number] {
  const offset = withCursor.indexOf("|");
  return [withCursor.slice(0, offset) + withCursor.slice(offset + 1), offset];
}

const fence = (body: string) =>
  `# Title\n\nSome text.\n\n\`\`\`d3 A caption\n${body}\n\`\`\`\n\nMore text.\n`;

describe("completionContext", () => {
  test("between the quotes of a finished import: the path typed so far", () => {
    const [markdown, offset] = at(fence('import { demoDots } from "./demo-bl|ocks"'));
    const context = completionContext(markdown, offset);
    expect(context).toEqual({ kind: "path", typed: "./demo-bl", start: offset - 9 });
  });

  test("between the braces of a finished import: the name typed so far and the path", () => {
    const [markdown, offset] = at(fence('import { demoDots, de| } from "./demo-blocks"'));
    expect(completionContext(markdown, offset)).toEqual({
      kind: "names",
      typed: "de",
      start: offset - 2,
      path: "./demo-blocks",
    });
  });

  test("a half-typed import still gives the path being typed", () => {
    // No closing quote yet, so the fence's import does not parse.
    const [markdown, offset] = at(fence('import { demoDots } from "./ch|'));
    expect(completionContext(markdown, offset)).toEqual({
      kind: "path",
      typed: "./ch",
      start: offset - 4,
    });
  });

  test("right after an opening brace, with nothing else written yet: names, with no path", () => {
    const [markdown, offset] = at(fence("import {|"));
    expect(completionContext(markdown, offset)).toEqual({
      kind: "names",
      typed: "",
      start: offset,
      path: null,
    });
  });

  test("an import across several lines works the same", () => {
    const [markdown, offset] = at(fence('import {\n  demoDots,\n  demoB|\n} from "./demo-blocks"'));
    expect(completionContext(markdown, offset)).toMatchObject({
      kind: "names",
      typed: "demoB",
      path: "./demo-blocks",
    });
  });

  test("elsewhere in the fence, or outside it, there is nothing to complete", () => {
    expect(completionContext(...at(fence('import { demoDots } |from "./demo-blocks"')))).toEqual({
      kind: "none",
    });
    expect(completionContext(...at(fence('import { demoDots } from "./demo-blocks"|')))).toEqual({
      kind: "none",
    });
    expect(completionContext(...at(`Text with from "./x| outside.\n${fence("")}`))).toEqual({
      kind: "none",
    });
  });

  test("a fence of another language is not a d3 fence", () => {
    const [markdown, offset] = at('```ts\nimport { a } from "./b|"\n```\n');
    expect(completionContext(markdown, offset)).toEqual({ kind: "none" });
  });
});

describe("targetAt", () => {
  test("on an imported name: that name", () => {
    const [markdown, offset] = at(fence('import { demoDots, demo|Bars } from "./demo-blocks"'));
    const target = targetAt(markdown, offset);
    expect(target?.kind).toBe("name");
    expect(target?.span.text).toBe("demoBars");
    expect(target?.fence.path?.text).toBe("./demo-blocks");
  });

  test("on the path: the path", () => {
    const [markdown, offset] = at(fence('import { demoDots } from "./demo|-blocks"'));
    const target = targetAt(markdown, offset);
    expect(target?.kind).toBe("path");
    expect(target?.span.text).toBe("./demo-blocks");
  });

  test("on the keywords, or in a fence that does not parse: nothing", () => {
    expect(targetAt(...at(fence('imp|ort { demoDots } from "./demo-blocks"')))).toBeNull();
    expect(targetAt(...at(fence('import { demo|Dots } from "./demo-blocks')))).toBeNull();
  });
});
