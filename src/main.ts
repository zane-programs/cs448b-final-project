// Entry point. This is the only file that reads the page URL; everything else takes plain options,
// so the app can be mounted into any element, more than once per page (docs/architecture.md §4.4).
//
// Lane A: add the WebGL2 check and the static fallback panel here (§9).

import { mount } from "./app";

const container = document.querySelector<HTMLElement>("#app");
const params = new URLSearchParams(location.search);

if (container) {
  void mount(container, {
    sceneUrl: `./scenes/${params.get("scene") ?? "test"}/scene.json`,
    exhibits: [],
    autofocus: true,
    debug: params.has("debug"),
    test: params.has("test"),
  });
}
