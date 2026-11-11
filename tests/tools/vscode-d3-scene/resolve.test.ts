// Which file a fence's path names, and what is offered while a path is typed
// (tools/vscode-d3-scene/src/resolve.ts). The disk is a made-up folder tree.

import { describe, expect, test } from "vitest";
import {
  type FolderEntry,
  pathCompletions,
  resolveModule,
} from "../../../tools/vscode-d3-scene/src/resolve";

// /project/explainers/intro.md is the explainer; the paths below are what is on "disk".
const markdownFile = "/project/explainers/intro.md";
const disk = new Set([
  "/project/explainers/intro.md",
  "/project/explainers/blocks.ts",
  "/project/explainers/Widget.tsx",
  "/project/explainers/charts/index.ts",
  "/project/explainers/charts/bars.ts",
  "/project/explainers/charts/types.d.ts",
  "/project/shared/axis.ts",
]);
const isFile = (path: string) => disk.has(path);

describe("resolveModule", () => {
  test("a path without an extension names the .ts file", () => {
    expect(resolveModule(markdownFile, "./blocks", isFile)).toBe("/project/explainers/blocks.ts");
  });

  test("or the .tsx file", () => {
    expect(resolveModule(markdownFile, "./Widget", isFile)).toBe("/project/explainers/Widget.tsx");
  });

  test("a folder names its index.ts", () => {
    expect(resolveModule(markdownFile, "./charts", isFile)).toBe(
      "/project/explainers/charts/index.ts",
    );
  });

  test("a path can go up and into other folders", () => {
    expect(resolveModule(markdownFile, "../shared/axis", isFile)).toBe("/project/shared/axis.ts");
    expect(resolveModule(markdownFile, "./charts/bars", isFile)).toBe(
      "/project/explainers/charts/bars.ts",
    );
  });

  test("a path written with its extension also names the file", () => {
    expect(resolveModule(markdownFile, "./blocks.ts", isFile)).toBe(
      "/project/explainers/blocks.ts",
    );
  });

  test("a path that names no file gives null", () => {
    expect(resolveModule(markdownFile, "./missing", isFile)).toBeNull();
    expect(resolveModule(markdownFile, "../blocks", isFile)).toBeNull();
    // The Markdown file is a file, but not a module.
    expect(resolveModule(markdownFile, "./intro", isFile)).toBeNull();
  });

  test("a path that is not relative is not resolved", () => {
    expect(resolveModule(markdownFile, "blocks", isFile)).toBeNull();
    expect(resolveModule(markdownFile, "d3-scene/examples/demo-blocks", isFile)).toBeNull();
  });
});

describe("pathCompletions", () => {
  // Lists a folder of the made-up disk: its files, and the folders below it.
  const listFolder = (folder: string): FolderEntry[] => {
    const prefix = folder.endsWith("/") ? folder : `${folder}/`;
    const entries = new Map<string, boolean>();
    for (const path of disk) {
      if (!path.startsWith(prefix)) continue;
      const [first = "", ...rest] = path.slice(prefix.length).split("/");
      entries.set(first, rest.length > 0);
    }
    return [...entries].map(([name, isFolder]) => ({ name, isFolder }));
  };
  const labels = (typed: string) =>
    pathCompletions(markdownFile, typed, listFolder).map((c) =>
      c.isFolder ? `${c.label}/` : c.label,
    );

  test("before the first slash, a path can only start with . or ..", () => {
    expect(labels("")).toEqual(["./", "../"]);
    expect(labels(".")).toEqual(["./", "../"]);
  });

  test("lists folders and modules without their extension, but not other files", () => {
    expect(labels("./")).toEqual(["blocks", "Widget", "charts/"]);
  });

  test("lists the folder the typed part points to, whatever comes after the last slash", () => {
    expect(labels("./charts/ba")).toEqual(["index", "bars"]); // no types.d.ts: it holds no blocks
  });

  test("after ../ it offers going up again", () => {
    expect(labels("../")).toEqual(["../", "explainers/", "shared/"]);
  });

  test("a folder that does not exist offers nothing", () => {
    expect(labels("./nowhere/")).toEqual([]);
  });
});
