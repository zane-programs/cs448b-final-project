import { describe, expect, test } from "vitest";
import { compileMarkdown, FenceError } from "../../../lib/markdown/compile";

/**
 * Runs the module compileMarkdown wrote, with stand-ins for what it imports, and returns what it
 * handed to explainer(): the sections' HTML and the blocks by name.
 */
function run(moduleSource: string): { sections: string[]; blocks: Record<string, unknown> } {
  const imported: string[] = [];
  const body = moduleSource
    // import { a, b } from "./x";  →  note the names; each becomes a string naming where it came from
    .replace(/^import \{ ([^}]*) \} from ("[^"]*");$/gm, (_line, names: string, path: string) => {
      if (path === '"d3-scene"') return "";
      imported.push(`${names} <- ${path}`);
      return names
        .split(", ")
        .map((name) => `const ${name} = ${JSON.stringify(`${name} from ${JSON.parse(path)}`)};`)
        .join("\n");
    })
    .replace("export default () => explainer(sections, blocks);", "return { sections, blocks };");
  return new Function(body)();
}

describe("compileMarkdown", () => {
  test("sections are split at top-level rules and rendered to HTML", () => {
    const { sections } = run(
      compileMarkdown("## One\n\nFirst *text*.\n\n---\n\n## Two\n\nSecond.\n"),
    );
    expect(sections).toHaveLength(2);
    expect(sections[0]).toContain("<h2>One</h2>");
    expect(sections[0]).toContain("<em>text</em>");
    expect(sections[1]).toContain("<h2>Two</h2>");
    expect(sections[1]).not.toContain("One");
  });

  test("a file with no rule is one section", () => {
    expect(run(compileMarkdown("Just text.\n")).sections).toHaveLength(1);
  });

  test("{{name}} becomes a span to fill, but not inside code", () => {
    const { sections } = run(compileMarkdown("There are {{ count }} rows, written `{{count}}`.\n"));
    expect(sections[0]).toContain('<span data-value="count"></span> rows');
    expect(sections[0]).toContain("<code>{{count}}</code>");
  });

  test("a d3 fence becomes a figure per imported block, with the caption, and real imports", () => {
    const source = [
      "Before.",
      "",
      "```d3 A <b>caption</b>",
      'import { dots, bars } from "./blocks"',
      "```",
      "",
      "```js",
      "const left = 'alone';",
      "```",
      "",
    ].join("\n");
    const { sections, blocks } = run(compileMarkdown(source));
    const html = sections[0] ?? "";

    expect(html).toContain('<figure class="d3s-figure" data-block="dots">');
    expect(html).toContain('<figure class="d3s-figure" data-block="bars">');
    // The caption is text, not markup.
    expect(html).toContain("<figcaption>A &lt;b&gt;caption&lt;/b&gt;</figcaption>");
    // Other code blocks are ordinary code.
    expect(html).toContain("<pre><code");
    expect(html).not.toContain("import {");

    expect(blocks).toEqual({ dots: "dots from ./blocks", bars: "bars from ./blocks" });
  });

  test("a block imported by two fences is imported once", () => {
    const fence = '```d3\nimport { dots } from "./blocks"\n```\n';
    const moduleSource = compileMarkdown(`${fence}\n---\n\n${fence}`);
    expect(moduleSource.match(/from "\.\/blocks"/g)).toHaveLength(1);
    expect(run(moduleSource).sections).toHaveLength(2);
  });

  test("a fence that is not an import fails, naming its line", () => {
    const source = "Text.\n\n```d3\nfigure.append('svg');\n```\n";
    expect(() => compileMarkdown(source)).toThrow(FenceError);
    try {
      compileMarkdown(source);
    } catch (error) {
      expect((error as FenceError).line).toBe(3);
    }
  });
});
