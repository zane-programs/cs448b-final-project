import { SceneView, type SceneViewOptions } from "../engine/SceneView";
import type { SceneClass } from "../scenes/Scene";
import { Page } from "./Page";

/** A page that is nothing but one 3D view, filling the window. */
export class HallPage extends Page {
  readonly view: SceneView;
  private readonly SceneClass: SceneClass;

  constructor(root: HTMLElement, SceneClass: SceneClass, options: SceneViewOptions = {}) {
    super(root);
    this.SceneClass = SceneClass;
    this.root.attr("class", "hall-page");
    // The view fills the window, so it may take the keyboard as soon as the reader enters.
    this.view = new SceneView(this.root, { autofocus: true, ...options });
  }

  override async build(): Promise<void> {
    await this.view.show(this.SceneClass);
  }
}
