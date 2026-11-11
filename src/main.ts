// Entry point. This is the only file that reads the page's address; it chooses a scene and mounts
// it on the #app element.
//
//   ?scene=<name>   one of SCENES (default: test)
//   ?debug          the debug view over the scene
//   ?test           expose the scene as window.__scene, for the browser tests

import { mount, type SceneClass } from "d3-scene";
import { DemoFireplace } from "d3-scene/examples/DemoFireplace";
import { DemoRoom } from "d3-scene/examples/DemoRoom";
import { Arrillaga } from "./scenes/Arrillaga";

/** The scenes by the name in the address. The two demos are the library's placeholders. */
const SCENES: Record<string, SceneClass> = {
  test: DemoRoom,
  dev: DemoFireplace,
  arrillaga: Arrillaga,
};

const params = new URLSearchParams(location.search);
const name = params.get("scene") ?? "test";
const Chosen = SCENES[name];

if (Chosen) {
  mount(Chosen, "#app", { debug: params.has("debug") }).then(
    (scene) => {
      if (params.has("test")) Object.assign(window, { __scene: scene });
    },
    // A scene that fails to load has already said why on the page itself; this is for the console.
    (error: unknown) => console.error(error),
  );
} else {
  const known = Object.keys(SCENES).join(", ");
  const app = document.querySelector("#app");
  if (app) app.textContent = `No scene is called "${name}". The address can name one of: ${known}.`;
}
