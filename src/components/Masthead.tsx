"use client";

import { useFrontmatter } from "./Article";

/**
 * The headline block: title, dek, byline and date, all from the frontmatter.
 *
 * It is drawn above the article by default. With `masthead: false` in the frontmatter it is
 * not, and you can write `<Masthead />` anywhere in the MDX (after an opening hook, say).
 */
export default function Masthead() {
  const { title, dek, author, date } = useFrontmatter();
  return (
    <header className="masthead">
      <h1>{title}</h1>
      {dek && <p className="masthead-dek">{dek}</p>}
      {(author || date) && (
        <p className="masthead-byline">
          {author && <span>By {author}</span>}
          {date && <time dateTime={date}>{formatDate(date)}</time>}
        </p>
      )}
    </header>
  );
}

/** "2026-12-10" → "December 10, 2026". Read as UTC so the day cannot shift with the time zone. */
function formatDate(date: string): string {
  return new Date(`${date}T00:00:00Z`).toLocaleDateString("en-US", {
    year: "numeric",
    month: "long",
    day: "numeric",
    timeZone: "UTC",
  });
}
