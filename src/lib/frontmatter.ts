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
