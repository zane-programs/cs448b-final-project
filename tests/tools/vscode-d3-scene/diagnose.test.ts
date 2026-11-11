// The red underlines the editor extension puts on d3 fences (tools/vscode-d3-scene/src/diagnose.ts):
// the right mistakes, on exactly the right text.

import { describe, expect, test } from "vitest";
import { fenceProblems } from "../../../tools/vscode-d3-scene/src/diagnose";

const markdownFile = "/project/intro.md";
const files = {
  isFile: (path: string) => path === "/project/blocks.ts",
  read: () => "export function demoDots() {}\nexport const demoBars = () => {};\n",
};

/** Each problem as the underlined text and the message. */
function underlined(markdown: string) {
  return fenceProblems(markdownFile, markdown, files).map((p) => ({
    text: markdown.slice(p.start, p.end),
    message: p.message,
  }));
}

describe("fenceProblems", () => {
  test("a fence whose names are all exported has no problems", () => {
    expect(underlined('```d3\nimport { demoDots, demoBars } from "./blocks"\n```\n')).toEqual([]);
  });

  test("a name the file does not export is underlined, and only that name", () => {
    expect(underlined('```d3\nimport { demoDots, demoPie } from "./blocks"\n```\n')).toEqual([
      { text: "demoPie", message: '"demoPie" is not exported by ./blocks' },
    ]);
  });

  test("a path that names no file is underlined", () => {
    const [problem] = underlined('```d3\nimport { demoDots } from "./blcoks"\n```\n');
    expect(problem?.text).toBe("./blcoks");
  });

  test("a body that is not one import is underlined whole, with the parser's message", () => {
    const [problem] = underlined("```d3\ndemoDots()\n```\n");
    expect(problem?.text).toBe("demoDots()");
    expect(problem?.message).toMatch(/one import/);
  });

  test("a path that is not relative is left to the build", () => {
    expect(underlined('```d3\nimport { anything } from "d3-scene/examples/x"\n```\n')).toEqual([]);
  });

  test("each fence of a document is checked", () => {
    const markdown = [
      "```d3",
      'import { demoDots } from "./blocks"',
      "```",
      "",
      "```d3",
      'import { nope } from "./blocks"',
      "```",
      "",
    ].join("\n");
    expect(underlined(markdown).map((p) => p.text)).toEqual(["nope"]);
  });
});
