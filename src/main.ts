// Entry point. This is the only file that reads the page URL; everything else takes plain options,
// so the app can be mounted into any element, more than once per page (docs/architecture.md §4.4).
//
//   ?scene=<id>   which public/scenes/<id>/scene.json to load (default: test)
//   ?debug        the debug view
//   ?test         window.__app, for the browser smoke tests

import "./styles/base.css";
import { mount } from "./app";
import { placeholderBars } from "./exhibits/placeholder";

const container = document.querySelector<HTMLElement>("#app");
const params = new URLSearchParams(location.search);

if (container && !hasWebGL2()) {
  showNoWebGL2(container);
} else if (container) {
  mount(container, {
    sceneUrl: `./scenes/${params.get("scene") ?? "test"}/scene.json`,
    exhibits: [placeholderBars],
    autofocus: true,
    debug: params.has("debug"),
    test: params.has("test"),
  }).catch((error) => console.error(error)); // mount has already shown the error in the page
}

function hasWebGL2(): boolean {
  try {
    return document.createElement("canvas").getContext("webgl2") !== null;
  } catch {
    return false;
  }
}

// There is no 2D-only version of the site (§9): say so, plainly, in place of the scene.
function showNoWebGL2(container: HTMLElement) {
  const panel = document.createElement("div");
  panel.className = "app-panel";
  const message = document.createElement("p");
  message.textContent =
    "This site draws a 3D scan of a dining hall with WebGL 2, which this browser does not " +
    "provide. A recent Chrome, Edge, Firefox or Safari on a computer or a recent iPhone will show it.";
  panel.append(message);
  container.replaceChildren(panel);
  container.classList.add("app-container");
}
