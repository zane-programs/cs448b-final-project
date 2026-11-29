import type { ComponentProps } from "react";

/**
 * A Markdown table, inside a frame that scrolls sideways when the table is wider than the
 * column. The frame can take keyboard focus so it can be scrolled without a mouse.
 */
export default function Table(props: ComponentProps<"table">) {
  return (
    // biome-ignore lint/a11y/noNoninteractiveTabindex: something that scrolls must be focusable.
    // biome-ignore lint/a11y/useSemanticElements: a <fieldset> is for form controls.
    <div className="table-scroll" role="group" aria-label="Table" tabIndex={0}>
      <table {...props} />
    </div>
  );
}
