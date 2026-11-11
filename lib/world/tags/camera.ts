import type { PerspectiveCamera } from "three";
import type { Pose } from "../../render/Manifest";
import type { SceneNode } from "../SceneNode";
import { type AttributeDefinition, tag } from "../tags";

/**
 * <camera>: the reader's eye. There is one per scene, made by the library; a scene has it as
 * `this.camera`. Its attributes are the reader's pose, so they read and transition like any other:
 *
 *   this.camera.attr("yaw")                                  which way the reader faces, radians
 *   this.camera.transition().duration(800).attr("x", 2)      slide sideways
 *   this.camera.transition().call(this.walk.to, "counter")   a guided move (walk.to turns the
 *                                                            short way round; a bare "yaw" does not)
 *
 * x and z are metres on the floor; yaw is the turn about the vertical (positive is to the left);
 * pitch is the tilt up or down; fov is the vertical field of view in degrees.
 */
tag<PerspectiveCamera>("camera", {
  create: (document) => document.camera,
  attributes: {
    x: pose("x"),
    z: pose("z"),
    yaw: pose("yaw"),
    pitch: pose("pitch"),
    fov: {
      get: (camera) => camera.fov,
      set(camera, value) {
        camera.fov = Number(value);
        camera.userData.fov = camera.fov; // Renderer.resize() keeps this in place of its default
        camera.updateProjectionMatrix();
      },
    },
  },
});

/** One field of the reader's pose, which the walk behaviour owns. */
function pose(key: keyof Pose): AttributeDefinition<PerspectiveCamera> {
  const walkOf = (node: SceneNode) => {
    const walk = node.document.walk;
    if (!walk) throw new Error("this <camera> is not connected to a walk behaviour");
    return walk;
  };
  return {
    get: (_camera, node) => walkOf(node).pose()[key],
    set: (_camera, value, node) => walkOf(node).setPose({ [key]: Number(value) }),
  };
}
