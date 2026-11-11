// What fill, opacity, shading and u-<name> do to a node's three.js materials
// (agents/d3-scene.md §5.5). These work on any node that is not a container: a primitive has one
// mesh, a loaded model has many, and each function treats every mesh inside the node alike.

import * as THREE from "three";

export type Shading = "flat" | "lit" | "toon";

/** What this file needs from a material, whichever class it is. */
export type NodeMaterial = THREE.Material & {
  color?: THREE.Color;
  map?: THREE.Texture | null;
  uniforms?: Record<string, THREE.IUniform>;
};

// A blended mesh must draw after the splats, which three.js draws at renderOrder 0
// (agents/web-app-spec.md §2.3).
const AFTER_SPLATS = 1;

function meshesOf(object: THREE.Object3D): THREE.Mesh[] {
  const meshes: THREE.Mesh[] = [];
  object.traverse((child) => {
    if (child instanceof THREE.Mesh) meshes.push(child);
  });
  return meshes;
}

/** Every material inside `object`. */
export function materialsOf(object: THREE.Object3D): NodeMaterial[] {
  return meshesOf(object).flatMap((mesh) => mesh.material as NodeMaterial | NodeMaterial[]);
}

/**
 * A copy of a loaded model for one node. The meshes share the model's geometry, but each copy gets
 * materials of its own, so a fill on one node does not recolour every other node of that model.
 */
export function cloneWithOwnMaterials(model: THREE.Object3D): THREE.Object3D {
  const copy = model.clone();
  for (const mesh of meshesOf(copy)) {
    mesh.material = Array.isArray(mesh.material)
      ? mesh.material.map((material) => material.clone())
      : mesh.material.clone();
  }
  return copy;
}

/** Sets the colour of every material that has one. `style` is any CSS colour string. */
export function setFill(object: THREE.Object3D, style: string): void {
  for (const material of materialsOf(object)) material.color?.setStyle(style);
}

/**
 * Sets how see-through the node is, and moves it between three.js's two drawing passes to match.
 *
 * Why the passes matter (agents/web-app-spec.md §2.3): splats are drawn in the transparent pass and
 * never write depth. An opaque mesh therefore sorts correctly against the scan. A see-through one
 * must be blended on top of the splats, without writing depth, and then shows through scanned
 * surfaces in front of it. A material with alphaHash or alphaTest stays in the opaque pass
 * (dithered or cut out, but correctly hidden by the scan), so it is left there.
 */
export function setOpacity(object: THREE.Object3D, opacity: number): void {
  for (const mesh of meshesOf(object)) {
    const materials = mesh.material as NodeMaterial | NodeMaterial[];
    let anyBlended = false;
    for (const material of Array.isArray(materials) ? materials : [materials]) {
      material.opacity = opacity;
      const blended = opacity < 1 && !material.alphaHash && material.alphaTest === 0;
      anyBlended ||= blended;
      if (material.transparent !== blended) {
        material.transparent = blended;
        material.depthWrite = !blended;
        material.needsUpdate = true; // three.js compiles "opaque" into the shader
      }
    }
    mesh.renderOrder = anyBlended ? AFTER_SPLATS : 0;
  }
}

const SHADED = {
  flat: THREE.MeshBasicMaterial, // unlit: a colour reaches the screen unchanged
  lit: THREE.MeshStandardMaterial, // responds to the room's lights
  toon: THREE.MeshToonMaterial, // lit in a few flat bands
};

/**
 * Swaps every material for one of the named kind, keeping its colour, texture and transparency.
 * A custom shader material is left as it is: its shading is its own code.
 */
export function setShading(object: THREE.Object3D, shading: Shading): void {
  const Material = SHADED[shading];
  if (!Material) throw new Error(`shading must be "flat", "lit" or "toon", got "${shading}"`);
  const convert = (from: NodeMaterial): NodeMaterial => {
    if (from instanceof Material || from instanceof THREE.ShaderMaterial) return from;
    const to = new Material({
      color: from.color ?? 0xffffff,
      map: from.map ?? null,
      opacity: from.opacity,
      transparent: from.transparent,
      depthWrite: from.depthWrite,
      side: from.side,
      alphaTest: from.alphaTest,
    });
    from.dispose();
    return to;
  };
  for (const mesh of meshesOf(object)) {
    const materials = mesh.material as NodeMaterial | NodeMaterial[];
    mesh.material = Array.isArray(materials) ? materials.map(convert) : convert(materials);
  }
}

/** Replaces every material inside `object` with `material`: where a custom shader goes in. */
export function setMaterial(object: THREE.Object3D, material: THREE.Material): void {
  for (const mesh of meshesOf(object)) mesh.material = material;
}

/** The uniforms called `name` on the node's shader materials; an error if there are none. */
export function uniformsNamed(object: THREE.Object3D, name: string): THREE.IUniform[] {
  const uniforms = materialsOf(object).flatMap((material) => material.uniforms?.[name] ?? []);
  if (uniforms.length === 0) throw new Error(`scene attribute "u-${name}": no such uniform`);
  return uniforms;
}
