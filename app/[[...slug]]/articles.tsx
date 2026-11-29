"use client";

// The articles, as Client Components.
//
// A cell is a function written inside MDX and handed to <D3>, and Next.js only lets functions
// pass between components that are both on the client. Importing the MDX files from this
// "use client" file puts them there. The pages are still rendered to static HTML at build time.

import ArticleContent from "../../content/article/index.mdx";
import ExampleContent from "../../content/example/index.mdx";

export { ArticleContent, ExampleContent };
