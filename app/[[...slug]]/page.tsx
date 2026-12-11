import { existsSync } from "node:fs";
import { join } from "node:path";
import type { Metadata } from "next";
import Article from "@/components/Article";
import type { DemoVideoFiles } from "@/components/DemoVideo";
import articleFrontmatter from "../../content/article/index.mdx?frontmatter" with {
  turbopackAs: "*.js",
  turbopackLoader: "../../mdx/frontmatter-loader.mjs",
};
import exampleFrontmatter from "../../content/example/index.mdx?frontmatter" with {
  turbopackAs: "*.js",
  turbopackLoader: "../../mdx/frontmatter-loader.mjs",
};
import site from "../../site.config";
import { ArticleContent, ExampleContent } from "./articles";

// The site has one article, at /. The engine's demo article is at /example/ while
// `includeExample` is on in site.config.ts. Each entry: URL path, frontmatter and body.
const pages = [
  { path: "", frontmatter: articleFrontmatter, Content: ArticleContent },
  ...(site.includeExample
    ? [{ path: "example", frontmatter: exampleFrontmatter, Content: ExampleContent }]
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

/** The demo video in public/video/, if there is one: drop in demo.mp4 and the button appears. */
function findDemoVideo(): DemoVideoFiles | undefined {
  const has = (name: string) => existsSync(join(process.cwd(), "public/video", name));
  if (!has("demo.mp4")) return undefined;
  return {
    src: "/video/demo.mp4",
    poster: has("demo.jpg") ? "/video/demo.jpg" : undefined,
    captions: has("demo.vtt") ? "/video/demo.vtt" : undefined,
  };
}

export default async function Page(props: Props) {
  const { path, frontmatter, Content } = await findPage(props);
  return (
    <Article frontmatter={frontmatter} demoVideo={path === "" ? findDemoVideo() : undefined}>
      <Content />
    </Article>
  );
}
