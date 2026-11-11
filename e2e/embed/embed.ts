// A development-only page with two instances of the app in 600 × 400 boxes on a scrolling page,
// for e2e/embed.spec.ts (§4.4: mount into any container; two instances on one page).
//
//   just dev (or pnpm dev), then open http://localhost:5173/e2e/embed/

import { mount } from "../../src/app";
import { placeholderBars } from "../../src/exhibits/placeholder";
import type { App } from "../../src/types";

const apps: App[] = await Promise.all(
  ["#left", "#right"].map((selector) => {
    const container = document.querySelector<HTMLElement>(selector);
    if (!container) throw new Error(`no ${selector} element`);
    return mount(container, { sceneUrl: "/scenes/test/scene.json", exhibits: [placeholderBars] });
  }),
);
Object.assign(window, { __apps: apps });
