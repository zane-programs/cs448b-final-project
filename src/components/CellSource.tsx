import type { ReactNode } from "react";

/**
 * The "View source" disclosure under a cell written as `<D3 showSource …>`.
 * mdx/remark-cell-source.mjs puts it there at build time; you do not write it yourself.
 */
export default function CellSource({ children }: { children: ReactNode }) {
  return (
    <details className="cell-source">
      <summary>View source</summary>
      {children}
    </details>
  );
}
