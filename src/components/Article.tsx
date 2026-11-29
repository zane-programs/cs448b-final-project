"use client";

import { createContext, type ReactNode, useContext } from "react";
import type { Frontmatter } from "@/lib/frontmatter";
import Masthead from "./Masthead";

const FrontmatterContext = createContext<Frontmatter | null>(null);

/** The frontmatter of the article being shown, for components such as the masthead. */
export function useFrontmatter(): Frontmatter {
  const frontmatter = useContext(FrontmatterContext);
  if (!frontmatter) throw new Error("useFrontmatter() must be used inside an <Article>.");
  return frontmatter;
}

/**
 * The frame around an article: the column layout (see src/styles/layout.css), the masthead,
 * and the frontmatter switches that are styled with CSS.
 */
export default function Article({
  frontmatter,
  children,
}: {
  frontmatter: Frontmatter;
  children: ReactNode;
}) {
  return (
    <FrontmatterContext value={frontmatter}>
      <article className="article" data-drop-cap={frontmatter.dropCap || undefined}>
        {frontmatter.masthead && <Masthead />}
        {children}
      </article>
    </FrontmatterContext>
  );
}
