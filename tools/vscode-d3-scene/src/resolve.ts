// Which file a fence's path names, and what to offer while the path is being typed.
//
// The path is written relative to the Markdown file and without an extension, the way the build
// (Vite) reads it: "./demo-blocks" is demo-blocks.ts. Nothing here touches the disk itself; the
// caller passes in how to ask "is this a file?" and "what is in this folder?", so the tests can
// answer from a made-up folder tree.

import { dirname, join } from "node:path";

/** One entry of a folder, as the caller lists it. */
export interface FolderEntry {
  name: string;
  isFolder: boolean;
}

/** A completion for the next part of a path: a folder, or a module shown without its extension. */
export interface PathCompletion {
  label: string;
  isFolder: boolean;
}

// The files a path without an extension may name, tried in this order (Vite's order for these).
const CANDIDATES = [".ts", ".tsx", "/index.ts", "/index.tsx"];

/**
 * The file a fence's path names, or null when there is none. `markdownFile` is the absolute path
 * of the .md file; `written` is the path as written between the quotes.
 */
export function resolveModule(
  markdownFile: string,
  written: string,
  isFile: (path: string) => boolean,
): string | null {
  // Only relative paths are checked. A bare name (a package) is not a block file next to the
  // explainer, and the build would report it anyway.
  if (!written.startsWith("./") && !written.startsWith("../")) return null;
  const base = join(dirname(markdownFile), written);
  // A path written with its extension also works in the build, so it is accepted as it is.
  if (/\.tsx?$/.test(written) && isFile(base)) return base;
  for (const ending of CANDIDATES) {
    if (isFile(base + ending)) return base + ending;
  }
  return null;
}

/**
 * What can come next in a path that has been typed as far as `typed`: the folders and the
 * TypeScript modules in the folder the typed part points to.
 */
export function pathCompletions(
  markdownFile: string,
  typed: string,
  listFolder: (path: string) => FolderEntry[],
): PathCompletion[] {
  // Everything up to the last slash is the folder; what comes after it is being completed.
  const folderPart = typed.slice(0, typed.lastIndexOf("/") + 1);

  // A path has to start with ./ or ../, so that is all there is to offer before the first slash.
  if (folderPart === "") {
    return [
      { label: ".", isFolder: true },
      { label: "..", isFolder: true },
    ];
  }

  const completions: PathCompletion[] = [];
  // After "../" (or "../../"), going up once more is also a choice.
  if (/^(\.\.\/)+$/.test(folderPart)) completions.push({ label: "..", isFolder: true });

  for (const entry of listFolder(join(dirname(markdownFile), folderPart))) {
    if (entry.name.startsWith(".") || entry.name === "node_modules") continue;
    if (entry.isFolder) {
      completions.push({ label: entry.name, isFolder: true });
    } else if (/\.tsx?$/.test(entry.name) && !entry.name.endsWith(".d.ts")) {
      // A .d.ts file only describes types, so it cannot hold a block.
      completions.push({ label: entry.name.replace(/\.tsx?$/, ""), isFolder: false });
    }
  }
  return completions;
}
