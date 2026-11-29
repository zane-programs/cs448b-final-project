import { readFileSync } from "node:fs";
import path from "node:path";
import matter from "gray-matter";

/** The settings at the top of an article's index.mdx, between the `---` lines. */
export interface Frontmatter {
  title: string;
  /** One or two sentences under the headline. */
  dek?: string;
  author?: string;
  /** Publication date as YYYY-MM-DD. */
  date?: string;
  /** For search engines and link previews. Falls back to the dek. */
  description?: string;
  /** Draw the masthead above the article. Set to false to place `<Masthead />` yourself. */
  masthead: boolean;
  /** Start the first paragraph with a large initial: with a floral ornament, or plain. */
  dropCap: false | "floral" | "plain";
}

/** Read and check the frontmatter of `content/<folder>/index.mdx`. Runs at build time only. */
export function readFrontmatter(folder: string): Frontmatter {
  const file = path.join(process.cwd(), "content", folder, "index.mdx");
  const { data } = matter(readFileSync(file, "utf8"));

  if (typeof data.title !== "string" || data.title === "") {
    throw new Error(`${file}: the frontmatter needs a title.`);
  }
  const dropCap = data.dropCap === true ? "floral" : (data.dropCap ?? false);
  if (dropCap !== false && dropCap !== "floral" && dropCap !== "plain") {
    throw new Error(`${file}: dropCap must be true, false, "floral" or "plain".`);
  }

  return {
    title: data.title,
    dek: data.dek,
    author: data.author,
    // YAML reads a bare 2026-12-10 as a Date. Keep only the calendar day.
    date: data.date instanceof Date ? data.date.toISOString().slice(0, 10) : data.date,
    description: data.description,
    masthead: data.masthead !== false,
    dropCap,
  };
}
