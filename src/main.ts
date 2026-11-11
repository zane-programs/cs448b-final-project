// Entry point. This is the only file that reads the page's address; it chooses a Page, constructs
// it on the #app element, and builds it.
//
//   ?scene=<name>   the hall page showing one of SCENES (default: test)
//   ?page=article   the demo article instead
//   ?debug          on a hall page: the debug view over the scene
//   ?test           expose the page as window.__page, for the browser tests

import { DemoArticle } from "./pages/DemoArticle";
import { HallPage } from "./pages/HallPage";
import type { Page } from "./pages/Page";
import { Arrillaga } from "./scenes/Arrillaga";
import { DemoFireplace } from "./scenes/DemoFireplace";
import { DemoRoom } from "./scenes/DemoRoom";
import type { SceneClass } from "./scenes/Scene";

/** The scenes a hall page can show, by the name in the address. */
const SCENES: Record<string, SceneClass> = {
  test: DemoRoom,
  dev: DemoFireplace,
  arrillaga: Arrillaga,
};

const root = document.querySelector<HTMLElement>("#app");
if (!root) throw new Error("index.html has no #app element");
const params = new URLSearchParams(location.search);

const page = choosePage(root);
if (page) {
  if (params.has("test")) Object.assign(window, { __page: page });
  // A page that fails to build has already said why on the page itself; this is for the console.
  Promise.resolve(page.build()).catch((error: unknown) => console.error(error));
}

function choosePage(root: HTMLElement): Page | null {
  if (params.get("page") === "article") return new DemoArticle(root);

  const name = params.get("scene") ?? "test";
  const SceneClass = SCENES[name];
  if (!SceneClass) {
    const known = Object.keys(SCENES).join(", ");
    root.textContent = `No scene is called "${name}". The address can name one of: ${known}.`;
    return null;
  }
  return new HallPage(root, SceneClass, { debug: params.has("debug") });
}
