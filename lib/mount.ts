import type { Scene, SceneClass } from "./Scene";
import { SceneView, type SceneViewOptions } from "./SceneView";

/**
 * Starts a scene in an element of the page and resolves with it once it is built and drawing:
 *
 *   const room = await mount(DemoRoom, "#app");
 *
 * `target` is an element or a CSS selector for one. The scene fills it and replaces whatever was
 * in it. If the scene cannot be shown (no WebGL 2, a file that does not load, an error in the
 * scene's own build()), the reason is put on the page and the promise rejects with it.
 */
export function mount<S extends Scene>(
  SceneClass: SceneClass<S>,
  target: string | HTMLElement,
  options: SceneViewOptions = {},
): Promise<S> {
  const element = typeof target === "string" ? document.querySelector<HTMLElement>(target) : target;
  if (!element) throw new Error(`mount: nothing on the page matches "${String(target)}"`);
  return new SceneView(element, options).show(SceneClass);
}
