// Tell the MDX types which JSX they are describing. React 19 no longer declares a global `JSX`
// namespace, so this points MDX at React's own. (From the MDX documentation, "Types".)

import type { JSX as ReactJSX } from "react/jsx-runtime";

declare module "mdx/types.js" {
  namespace JSX {
    type Element = ReactJSX.Element;
    type ElementClass = ReactJSX.ElementClass;
    type IntrinsicElements = ReactJSX.IntrinsicElements;
  }
}
