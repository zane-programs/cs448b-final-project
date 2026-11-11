import { BufferGeometry, Mesh, MeshBasicMaterial } from "three";
import { tag } from "../tags";

/**
 * <mesh>: any geometry and any material, given as properties:
 *
 *   world.append("mesh")
 *       .property("geometry", new THREE.TorusGeometry(0.2, 0.05))
 *       .property("material", new THREE.ShaderMaterial({ … }));
 *
 * It is empty until then. The uniforms of a shader material are the `u-<name>` attributes.
 */
tag("mesh", { create: () => new Mesh(new BufferGeometry(), new MeshBasicMaterial()) });
