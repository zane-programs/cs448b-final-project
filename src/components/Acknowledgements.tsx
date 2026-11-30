"use client";

import { useRef } from "react";
import type { AcknowledgementGroup } from "@/lib/acknowledgements";

/**
 * The "Acknowledgements" button in the footer and the dialog it opens.
 *
 * It is a native <dialog> opened with showModal(), so the browser handles what a modal needs:
 * focus moves in and returns to the button on close, Tab stays inside, and Escape closes it.
 */
export default function Acknowledgements({ groups }: { groups: AcknowledgementGroup[] }) {
  const dialog = useRef<HTMLDialogElement>(null);

  return (
    <>
      <button type="button" className="footer-button" onClick={() => dialog.current?.showModal()}>
        Acknowledgements
      </button>

      {/* biome-ignore lint/a11y/useKeyWithClickEvents: the click only closes the dialog from its
          backdrop; the keyboard closes it with Escape, which the browser handles. */}
      <dialog
        ref={dialog}
        className="acknowledgements"
        aria-labelledby="acknowledgements-title"
        // A click on the dimmed backdrop lands on the <dialog> element itself.
        onClick={(event) => {
          if (event.target === dialog.current) dialog.current.close();
        }}
      >
        <div className="acknowledgements-panel">
          <div className="acknowledgements-head">
            <h2 id="acknowledgements-title">Acknowledgements</h2>
            <button type="button" className="footer-button" onClick={() => dialog.current?.close()}>
              Close
            </button>
          </div>
          {groups.map((group) => (
            <AcknowledgementList key={group.name} group={group} />
          ))}
        </div>
      </dialog>
    </>
  );
}

function AcknowledgementList({ group }: { group: AcknowledgementGroup }) {
  return (
    <section>
      <h3>{group.name}</h3>
      <p className={group.showDescription ? undefined : "sr-only"}>{group.description}</p>
      <ul>
        {group.acknowledgements.map((entry) => (
          <li key={entry.name}>
            <a href={entry.url}>{entry.name}</a>
            <span>
              {entry.content}
              {entry.note && ` · ${entry.note}`}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
