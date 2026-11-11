// Which names the editor extension believes a module exports (tools/vscode-d3-scene/src/exports.ts).
// A wrong answer shows up as a false red underline in an explainer, or a block missing from
// completion.

import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";
import { exportedNames } from "../../../tools/vscode-d3-scene/src/exports";

const names = (source: string) => exportedNames(source).map((e) => e.name);

describe("exportedNames", () => {
  test("finds each form of top-level export", () => {
    const source = [
      "export function plain() {}",
      "export async function later() {}",
      "export function* steps() {}",
      "export const one = 1;",
      "export let two = 2;",
      "export var three = 3;",
      "export class Thing {}",
      "export abstract class Shape {}",
      "const a = 1, b = 2;",
      "export { a, b as renamed };",
      'export { fromElsewhere } from "./other";',
    ].join("\n");
    expect(names(source)).toEqual([
      "plain",
      "later",
      "steps",
      "one",
      "two",
      "three",
      "Thing",
      "Shape",
      "a",
      "renamed",
      "fromElsewhere",
    ]);
  });

  test("gives the offset of the name itself, so go-to-definition lands on it", () => {
    const source = "// blocks\nexport function demoDots(figure) {}\nexport { x as y };\n";
    for (const exported of exportedNames(source)) {
      expect(source.slice(exported.start, exported.end)).toBe(exported.name);
    }
  });

  test("a name in a comment or a string is not an export", () => {
    const source = [
      "// export function inLineComment() {}",
      "/* export const inBlockComment = 1; */",
      "/**",
      " * export class InDocComment {}",
      " */",
      'const text = "export function inString() {}";',
      "const other = 'export { inSingleQuotes }';",
      // biome-ignore lint/suspicious/noTemplateCurlyInString: this is source text for the scanner
      "const template = `export const inTemplate = ${1}`;",
      "const pattern = /export function inRegex/;",
      "export const real = 1;",
    ].join("\n");
    expect(names(source)).toEqual(["real"]);
  });

  test("a brace inside a string does not hide the exports after it", () => {
    const source = 'const open = "{";\nexport const after = 1;\n';
    expect(names(source)).toEqual(["after"]);
  });

  test("only the top level counts: an export inside a namespace is not one of the module's", () => {
    const source = "namespace Inside {\n  export const inner = 1;\n}\nexport const outer = 2;\n";
    expect(names(source)).toEqual(["outer"]);
  });

  test("leaves out types, default exports and export * (which needs another file)", () => {
    const source = [
      "export interface Options {}",
      "export type Row = { id: string };",
      "export type { Other } from './other';",
      "export { type Shape, value };",
      "export default function main() {}",
      "export { main as default };",
      'export * from "./more";',
    ].join("\n");
    expect(names(source)).toEqual(["value"]);
  });

  test("reads the example block file", () => {
    const source = readFileSync(
      new URL("../../../lib/examples/demo-blocks.ts", import.meta.url),
      "utf8",
    );
    expect(names(source)).toEqual(["demoDots"]);
  });
});
