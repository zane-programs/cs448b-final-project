"use client";

import { type ComponentProps, useRef, useState } from "react";

/**
 * A fenced code block. Shiki has already coloured it at build time (mdx/rehype-code.mjs);
 * this adds the frame, the optional file name, and the copy button.
 */
export default function CodeBlock({
  "data-code-html": highlighted,
  ...props
}: ComponentProps<"pre"> & { "data-title"?: string; "data-code-html"?: string }) {
  const pre = useRef<HTMLPreElement>(null);
  const [copied, setCopied] = useState(false);
  const title = props["data-title"];

  async function copy() {
    await navigator.clipboard.writeText(pre.current?.textContent ?? "");
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div className="code-block">
      {title && <p className="code-title">{title}</p>}
      {/* Shiki makes the <pre> focusable, so a keyboard user can scroll a long line. Something
          focusable needs a name, and a name needs a role to belong to. */}
      {/* biome-ignore lint/a11y/useSemanticElements: a <pre> is the right element for code. */}
      <pre
        {...props}
        // Shiki serializes its own token nodes and escapes the author's code as text.
        dangerouslySetInnerHTML={highlighted === undefined ? undefined : { __html: highlighted }}
        ref={pre}
        role="group"
        aria-label={title ? `Code: ${title}` : "Code"}
      />
      <button type="button" className="code-copy" onClick={copy}>
        {/* The text changes inside a live region, so "Copied" is also announced. */}
        <span aria-live="polite">{copied ? "Copied" : "Copy"}</span>
      </button>
    </div>
  );
}
