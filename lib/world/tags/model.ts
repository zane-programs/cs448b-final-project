import { Group, type Object3D } from "three";
import { cloneWithOwnMaterials } from "../appearance";
import { SceneEvent } from "../SceneEvent";
import { tag } from "../tags";

/**
 * <model href="…">: a glTF or GLB file, placed and styled like any other node:
 *
 *   world.append("model")
 *       .attr("href", "./models/tray.glb")
 *       .attr("position", [10, -3, 4])
 *       .attr("fill", "tomato")
 *       .on("load", () => …);
 *
 * A file is fetched once and shared by every node that names it. One listed in scene.json has
 * already arrived with the space, and is drawn at once. The node announces "load" when its model
 * is in place, and "error" (with the reason as event.message) if the file could not be read.
 */
tag<Group>("model", {
  create: () => new Group(),
  attributes: {
    href: {
      get: (group) => group.userData.href ?? null,
      set(group, value, node) {
        const href = String(value);
        if (group.userData.href === href) return;
        group.userData.href = href;

        const show = (model: Object3D): void => {
          group.clear().add(cloneWithOwnMaterials(model));
          node.restyle(); // .attr("fill", …) usually ran before the file arrived
        };
        const announce = (event: SceneEvent): void => {
          // Not if another href was set while this one was loading.
          if (group.userData.href === href) node.dispatchEvent(event);
        };

        const models = node.document.models;
        const ready = models.get(href);
        if (ready) {
          show(ready);
          // Announced a moment later, as for a file that had to be fetched, so that a listener
          // added after .attr("href", …) in the same chain still hears it.
          Promise.resolve().then(() => announce(new SceneEvent("load")));
          return;
        }
        models.load(href).then(
          (model) => {
            if (group.userData.href !== href) return;
            show(model);
            announce(new SceneEvent("load"));
          },
          (reason: unknown) => announce(new SceneEvent("error", { error: reason })),
        );
      },
    },
  },
});
