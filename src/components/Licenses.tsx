"use client";

import { useRef } from "react";
import type { LicenseEntry } from "@/lib/licenses";

/**
 * The "Licenses" button in the footer and the dialog it opens.
 *
 * It is a native <dialog> opened with showModal(), so the browser handles what a modal needs:
 * focus moves in and returns to the button on close, Tab stays inside, and Escape closes it.
 */
export default function Licenses({
  typefaces,
  libraries,
}: {
  typefaces: LicenseEntry[];
  libraries: LicenseEntry[];
}) {
  const dialog = useRef<HTMLDialogElement>(null);

  return (
    <>
      <button type="button" className="footer-button" onClick={() => dialog.current?.showModal()}>
        Licenses
      </button>

      {/* biome-ignore lint/a11y/useKeyWithClickEvents: the click only closes the dialog from its
          backdrop; the keyboard closes it with Escape, which the browser handles. */}
      <dialog
        ref={dialog}
        className="licenses"
        aria-labelledby="licenses-title"
        // A click on the dimmed backdrop lands on the <dialog> element itself.
        onClick={(event) => {
          if (event.target === dialog.current) dialog.current.close();
        }}
      >
        <div className="licenses-panel">
          <div className="licenses-head">
            <h2 id="licenses-title">Licenses</h2>
            <button type="button" className="footer-button" onClick={() => dialog.current?.close()}>
              Close
            </button>
          </div>
          <p className="sr-only">
            This site is built with open-source work, used under the licenses below.
          </p>
          <LicenseList title="Typefaces" entries={typefaces} />
          <LicenseList title="Libraries" entries={libraries} />
        </div>
      </dialog>
    </>
  );
}

function LicenseList({ title, entries }: { title: string; entries: LicenseEntry[] }) {
  return (
    <section>
      <h3>{title}</h3>
      <ul>
        {entries.map((entry) => (
          <li key={entry.name}>
            <a href={entry.url}>{entry.name}</a>
            <span>
              {entry.license}
              {entry.note && ` · ${entry.note}`}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
