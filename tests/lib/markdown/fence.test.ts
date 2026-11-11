import { describe, expect, test } from "vitest";
import { findFences } from "../../../lib/markdown/fence";

const source = [
  "## Title",
  "",
  "Some text.",
  "",
  "```d3 Rows as dots",
  'import { dots, bars } from "./blocks"',
  "```",
  "",
  "```ts",
  "const notAFence = 1;",
  "```",
  "",
  "````d3",
  "import { map } from '../shared/map';",
  "````",
  "",
].join("\n");

describe("findFences", () => {
  test("finds each d3 fence, with its line, caption, names and path", () => {
    const [first, second, ...rest] = findFences(source);
    expect(rest).toEqual([]);

    expect(first).toMatchObject({ line: 5, caption: "Rows as dots", problem: null });
    expect(first?.names.map((name) => name.text)).toEqual(["dots", "bars"]);
    expect(first?.path?.text).toBe("./blocks");

    // Four backticks, single quotes and a semicolon are all fine; no caption is an empty one.
    expect(second).toMatchObject({ line: 13, caption: "", problem: null });
    expect(second?.names.map((name) => name.text)).toEqual(["map"]);
    expect(second?.path?.text).toBe("../shared/map");
  });

  test("every span says where its text is in the whole source", () => {
    for (const fence of findFences(source)) {
      const spans = [fence.body, ...fence.names, ...(fence.path ? [fence.path] : [])];
      for (const span of spans) {
        expect(source.slice(span.start, span.end)).toBe(span.text);
      }
      expect(source.slice(fence.start, fence.start + 3)).toBe("```");
    }
  });

  test("a name that also appears in the path is located in the braces", () => {
    const text = '```d3\nimport { blocks } from "./blocks"\n```\n';
    const [fence] = findFences(text);
    const name = fence?.names[0];
    expect(text.slice(0, name?.start)).toBe("```d3\nimport { ");
  });

  test("an empty path is a span of no length, just inside the quotes", () => {
    const text = '```d3\nimport { dots } from ""\n```\n';
    const [fence] = findFences(text);
    expect(fence?.path).toEqual({
      text: "",
      start: text.indexOf('""') + 1,
      end: text.indexOf('""') + 1,
    });
  });

  test.each([
    ["an empty fence", ""],
    ["code that is not an import", "figure.append('svg');"],
    ["a default import", 'import dots from "./blocks"'],
    ["two statements", 'import { a } from "./a"\nimport { b } from "./b"'],
    ["no names between the braces", 'import { } from "./blocks"'],
    ["a renamed import", 'import { dots as d } from "./blocks"'],
  ])("%s is reported as a problem, with no names and no path", (_name, body) => {
    const [fence] = findFences(`\`\`\`d3\n${body}\n\`\`\`\n`);
    expect(fence?.problem).toEqual(expect.any(String));
    expect(fence?.names).toEqual([]);
    expect(fence?.path).toBeNull();
  });

  test("ignores d3 examples enclosed by another code fence", () => {
    expect(findFences('````md\n```d3\nimport { a } from "./a"\n```\n````\n')).toEqual([]);
  });

  test("accepts tilde fences and up to three spaces of indentation", () => {
    const text = '  ~~~d3 Caption\r\n  import { a } from "./a"\r\n  ~~~\r\n';
    const [fence] = findFences(text);
    expect(fence).toMatchObject({ caption: "Caption", problem: null });
    expect(fence?.names[0]?.text).toBe("a");
    expect(text.slice(fence?.body.start, fence?.body.end)).toBe(fence?.body.text);
  });

  test("a fence of another language whose name starts with d3 is not a d3 fence", () => {
    expect(findFences("```d3x\nimport { a } from './a'\n```\n")).toEqual([]);
  });
});
