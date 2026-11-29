import type { Metadata } from "next";
import Article from "@/components/Article";
import { readFrontmatter } from "@/lib/frontmatter";
import site from "../../site.config";
import { ArticleContent, ExampleContent } from "./articles";

// The site has one article, at /. The engine's demo article is at /example/ while
// `includeExample` is on in site.config.ts. Each entry: URL path → folder in content/.
const pages = [
  { path: "", folder: "article", Content: ArticleContent },
  ...(site.includeExample ? [{ path: "example", folder: "example", Content: ExampleContent }] : []),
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
  const { folder } = await findPage(props);
  const { title, dek, description } = readFrontmatter(folder);
  return { title, description: description ?? dek };
}

export default async function Page(props: Props) {
  const { folder, Content } = await findPage(props);
  return (
    <Article frontmatter={readFrontmatter(folder)}>
      <Content />
    </Article>
  );
}
