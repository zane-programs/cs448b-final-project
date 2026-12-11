import type { AcknowledgementGroup } from "@/lib/acknowledgements";

/**
 * The acknowledgements at the foot of the page, closed until the reader opens them.
 *
 * A native <details>: the browser makes the summary a button that Enter and Space toggle,
 * and tells screen readers whether it is open.
 */
export default function Acknowledgements({ groups }: { groups: AcknowledgementGroup[] }) {
  return (
    <details className="acknowledgements">
      <summary>
        <h2>Acknowledgements</h2>
      </summary>
      <div className="acknowledgements-panel">
        {groups.map((group) => (
          <AcknowledgementList key={group.name} group={group} />
        ))}
      </div>
    </details>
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
            {entry.detail && <p>{entry.detail}</p>}
            <span>
              {entry.contentUrl ? <a href={entry.contentUrl}>{entry.content}</a> : entry.content}
              {entry.content && entry.note && " · "}
              {entry.note}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
