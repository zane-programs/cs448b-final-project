import type { Metadata } from "next";
import Article from "@/components/Article";
import articleFrontmatter from "../../content/article/index.mdx?frontmatter" with {
  turbopackAs: "*.js",
  turbopackLoader: "../../mdx/frontmatter-loader.mjs",
};
import exampleFrontmatter from "../../content/example/index.mdx?frontmatter" with {
  turbopackAs: "*.js",
  turbopackLoader: "../../mdx/frontmatter-loader.mjs",
};
import pileLabFrontmatter from "../../content/pile-lab/index.mdx?frontmatter" with {
  turbopackAs: "*.js",
  turbopackLoader: "../../mdx/frontmatter-loader.mjs",
};
import site from "../../site.config";
import { ArticleContent, ExampleContent, PileLabContent } from "./articles";

// The site has one article, at /. The engine's demo article is at /example/ while
// `includeExample` is on in site.config.ts. Each entry: URL path, frontmatter and body.
const pages = [
  { path: "", frontmatter: articleFrontmatter, Content: ArticleContent },
  ...(site.includeExample
    ? [{ path: "example", frontmatter: exampleFrontmatter, Content: ExampleContent }]
    : []),
  // the pile chart experiments at /pile-lab/ exist on the dev server only
  ...(process.env.NODE_ENV === "development"
    ? [{ path: "pile-lab", frontmatter: pileLabFrontmatter, Content: PileLabContent }]
    : []),
];

type Props = { params: Promise<{ slug?: string[] }> };

async function findPage({ params }: Props) {
  const { slug = [] } = await params;
  const page = pages.find((candidate) => candidate.path === slug.join("/"));
  if (!page) throw new Error(`No article at /${slug.join("/")}`);
  return page;
}

/** Tells the static build which URLs exist. Nothing else is served. */
export function generateStaticParams() {
  return pages.map((page) => ({ slug: page.path === "" ? [] : [page.path] }));
}
export const dynamicParams = false;

export async function generateMetadata(props: Props): Promise<Metadata> {
  const {
    frontmatter: { title, dek, description },
  } = await findPage(props);
  return { title, description: description ?? dek };
}

export default async function Page(props: Props) {
  const { frontmatter, Content } = await findPage(props);
  return (
    <Article frontmatter={frontmatter}>
      <Content />
    </Article>
  );
}
