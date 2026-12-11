/** Site-wide switches. The article's own settings are in its frontmatter. */
const site = {
  /** Where the site is published. Used for absolute links in the page metadata. */
  url: "https://dining.shagworm.com",

  /** Build the engine's demo article at /example/. Set to false to leave it out of the site. */
  includeExample: true,

  /** The source code. The masthead links to it; leave empty to show no link. */
  repo: "https://github.com/zane-programs/cs448b-final-project",

  /** Ask search engines not to list the site. Set to false when the article is ready. */
  noindex: true,
};

export default site;
