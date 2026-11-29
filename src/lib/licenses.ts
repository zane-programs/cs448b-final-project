import { readFileSync } from "node:fs";
import path from "node:path";

export interface LicenseEntry {
  name: string;
  license: string;
  url: string;
  note?: string;
}

/** The typefaces bundled in app/fonts/, each with its licence text beside it. */
export const typefaces: LicenseEntry[] = [
  {
    name: "Fraunces",
    license: "SIL Open Font License 1.1",
    url: "https://github.com/undercasetype/Fraunces",
    note: "© The Fraunces Project Authors",
  },
  {
    name: "Cormorant Garamond",
    license: "SIL Open Font License 1.1",
    url: "https://github.com/CatharsisFonts/Cormorant",
    note: "© The Cormorant Project Authors",
  },
  {
    name: "IBM Plex Mono",
    license: "SIL Open Font License 1.1",
    url: "https://github.com/IBM/plex",
    note: "© IBM Corp.",
  },
];

/**
 * The libraries that run in the reader's browser: the `dependencies` in package.json.
 * Each one's licence is read from its own package.json, so this list cannot go out of date.
 * Runs at build time only.
 */
export function readLibraries(): LicenseEntry[] {
  const root = process.cwd();
  const read = (file: string) => JSON.parse(readFileSync(path.join(root, file), "utf8"));
  const names = Object.keys(read("package.json").dependencies ?? {});
  return names.sort().map((name) => {
    const manifest = read(`node_modules/${name}/package.json`);
    return {
      name,
      license: manifest.license ?? "See the package",
      url: `https://www.npmjs.com/package/${name}`,
    };
  });
}
