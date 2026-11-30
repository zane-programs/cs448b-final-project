import { readFileSync } from "node:fs";
import path from "node:path";

export interface AcknowledgementEntry {
  name: string;
  content: string;
  url: string;
  note?: string;
}

export interface AcknowledgementGroup {
  name: string;
  description: string;
  /** The description is read to screen readers either way; this also shows it on screen. */
  showDescription?: boolean;
  acknowledgements: AcknowledgementEntry[];
}

/** The typefaces bundled in app/fonts/, each with its licence text beside it. */
export const typefaces: AcknowledgementEntry[] = [
  {
    name: "Fraunces",
    content: "SIL Open Font License 1.1",
    url: "https://github.com/undercasetype/Fraunces",
    note: "© The Fraunces Project Authors",
  },
  {
    name: "Cormorant Garamond",
    content: "SIL Open Font License 1.1",
    url: "https://github.com/CatharsisFonts/Cormorant",
    note: "© The Cormorant Project Authors",
  },
  {
    name: "IBM Plex Mono",
    content: "SIL Open Font License 1.1",
    url: "https://github.com/IBM/plex",
    note: "© IBM Corp.",
  },
];

/**
 * The libraries that run in the reader's browser: the `dependencies` in package.json.
 * Each one's licence is read from its own package.json, so this list cannot go out of date.
 * Runs at build time only.
 */
export function readLibraries(): AcknowledgementEntry[] {
  const root = process.cwd();
  const read = (file: string) => JSON.parse(readFileSync(path.join(root, file), "utf8"));
  const names = Object.keys(read("package.json").dependencies ?? {});
  return names.sort().map((name) => {
    const manifest = read(`node_modules/${name}/package.json`);
    return {
      name,
      content: manifest.license ?? "See the package",
      url: `https://www.npmjs.com/package/${name}`,
    };
  });
}

const ACKNOWLEDGEMENTS = {
  licenses: {
    name: "Licenses",
    description: "This site is built with open-source work, used under the licenses below.",
    acknowledgements: [...typefaces, ...readLibraries()],
  },
} satisfies Record<string, AcknowledgementGroup>;

/** Groups to show first, in this order. The rest follow in the order they are written above. */
const ACKNOWLEDGEMENTS_ORDER_OVERRIDE = [] satisfies (keyof typeof ACKNOWLEDGEMENTS)[];

/** The groups in the order the dialog shows them. Runs at build time only. */
export const acknowledgementGroups: AcknowledgementGroup[] = [
  ...new Set([...ACKNOWLEDGEMENTS_ORDER_OVERRIDE, ...Object.keys(ACKNOWLEDGEMENTS)]),
].map((key) => ACKNOWLEDGEMENTS[key as keyof typeof ACKNOWLEDGEMENTS]);
