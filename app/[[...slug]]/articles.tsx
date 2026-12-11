"use client";

// The articles, as Client Components.
//
// A cell is a function written inside MDX and handed to <D3>, and Next.js only lets functions
// pass between components that are both on the client. Importing the MDX files from this
// "use client" file puts them there. The pages are still rendered to static HTML at build time.

import ArticleBody from "../../content/article/index.mdx";
import ExampleBody from "../../content/example/index.mdx";
import PileLabBody from "../../content/pile-lab/index.mdx";

// MDX also exports notebook stores and helpers. Give Fast Refresh a component-only
// parent where it can accept those modules' updates when the author saves.
export function ArticleContent() {
  return <ArticleBody />;
}

export function ExampleContent() {
  return <ExampleBody />;
}

export function PileLabContent() {
  return <PileLabBody />;
}
