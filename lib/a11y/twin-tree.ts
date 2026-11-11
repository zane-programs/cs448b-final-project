// Which 3D nodes get a twin element, and what each twin says (agents/d3-scene.md §9.2).
//
// A WebGL canvas is one opaque picture to a keyboard or a screen reader. So for every 3D node
// that carries a name or can be clicked, the library keeps a "twin": an invisible element of the
// page, in the same place on screen, that can take the focus and be read out. This file decides
// what the twins are; Twins.ts puts them on the page. It is pure: it only reads the node tree.

/** What this file reads from a 3D node. SceneNode (lib/world/SceneNode.ts) fits. */
export interface TwinSource {
  tagName: string;
  children: TwinSource[];
  object: { visible: boolean };
  /** The string of a <text> node. Only read on a <text>; other nodes have none. */
  readonly textContent: string;
  getAttribute(name: string): string | null;
  listensFor(type: string): boolean;
}

/** One twin: the node it stands for, and what the element for it should be. */
export interface Twin<Node extends TwinSource = TwinSource> {
  node: Node;
  /** The ARIA role. */
  role: string;
  /** The accessible name, or null for a twin that is read by its text. */
  label: string | null;
  /** What the element contains as text: the string of a <text> node. */
  text: string | null;
  /** Whether Tab stops on it. */
  focusable: boolean;
  /** Twins of the nodes inside this one. Only a group has any. */
  children: Twin<Node>[];
}

/**
 * The twins for a list of sibling nodes, in the order they are in the tree.
 *
 * A node gets a twin if it has an aria-label, a role, a click listener, or is a <text>. A group
 * with none of those gets no twin of its own; the twins of what is inside it take its place. A
 * node that is not visible, or has aria-hidden="true", is left out with everything inside it.
 */
export function twinsOf<Node extends TwinSource>(nodes: Node[]): Twin<Node>[] {
  const twins: Twin<Node>[] = [];
  for (const node of nodes) {
    if (!node.object.visible || node.getAttribute("aria-hidden") === "true") continue;
    // <html> holds real elements, which need no twin. The <camera> is not a mark.
    if (node.tagName === "html" || node.tagName === "camera") continue;

    const children = twinsOf(node.children as Node[]);
    const label = node.getAttribute("aria-label");
    const clickable = node.listensFor("click");
    const isText = node.tagName === "text";
    const explicitRole = node.getAttribute("role");
    if (label === null && explicitRole === null && !clickable && !isText) {
      twins.push(...children); // nothing to say about this node itself
      continue;
    }

    const tabindex = node.getAttribute("tabindex");
    twins.push({
      node,
      // A mark that can be clicked is a button; a named container is a group; a named mark that
      // only shows something is an image; text is just text.
      role:
        explicitRole ??
        (clickable ? "button" : children.length > 0 ? "group" : isText ? "none" : "img"),
      label,
      text: isText && label === null ? node.textContent : null,
      focusable: tabindex === null ? clickable : Number(tabindex) >= 0,
      children,
    });
  }
  return twins;
}

/** Every twin in a tree of them, parents before their children. */
export function flatten<Node extends TwinSource>(twins: Twin<Node>[]): Twin<Node>[] {
  return twins.flatMap((twin) => [twin, ...flatten(twin.children)]);
}

/** The clickable nodes that have no name: a screen reader would say only "button". */
export function unnamed<Node extends TwinSource>(twins: Twin<Node>[]): Node[] {
  return flatten(twins)
    .filter((twin) => twin.role === "button" && !twin.label && !twin.text)
    .map((twin) => twin.node);
}
