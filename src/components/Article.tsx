"use client";

import { createContext, type ReactNode, useContext } from "react";
import type { Frontmatter } from "@/lib/frontmatter";
import type { DemoVideoFiles } from "./DemoVideo";
import Masthead from "./Masthead";

const FrontmatterContext = createContext<Frontmatter | null>(null);
const DemoVideoContext = createContext<DemoVideoFiles | undefined>(undefined);

/** The demo video's files, when public/video/demo.mp4 exists, for the masthead's button. */
export function useDemoVideo(): DemoVideoFiles | undefined {
  return useContext(DemoVideoContext);
}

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
  demoVideo,
  children,
}: {
  frontmatter: Frontmatter;
  demoVideo?: DemoVideoFiles;
  children: ReactNode;
}) {
  return (
    <FrontmatterContext value={frontmatter}>
      <DemoVideoContext value={demoVideo}>
        <article className="article" data-drop-cap={frontmatter.dropCap || undefined}>
          {frontmatter.masthead && <Masthead />}
          {children}
        </article>
      </DemoVideoContext>
    </FrontmatterContext>
  );
}
