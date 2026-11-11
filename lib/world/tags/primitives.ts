import {
  BoxGeometry,
  CylinderGeometry,
  DoubleSide,
  Mesh,
  MeshBasicMaterial,
  PlaneGeometry,
  SphereGeometry,
} from "three";
import { tag } from "../tags";

// <box>, <cylinder>, <sphere>, <plane>: unit shapes sized by width, height and depth.
//
// Every node of a tag shares one unit geometry and gets its own material, so fill and opacity are
// per node. Box and cylinder stand on y = 0, so `height` grows upward from where they sit.
// MeshBasicMaterial is unlit: a D3 colour string reaches the screen unchanged.
const BOX = new BoxGeometry(1, 1, 1).translate(0, 0.5, 0);
const CYLINDER = new CylinderGeometry(0.5, 0.5, 1, 24).translate(0, 0.5, 0);
const SPHERE = new SphereGeometry(0.5, 24, 16);
const PLANE = new PlaneGeometry(1, 1);

tag("box", { create: () => new Mesh(BOX, new MeshBasicMaterial()) });
tag("cylinder", { create: () => new Mesh(CYLINDER, new MeshBasicMaterial()) });
tag("sphere", { create: () => new Mesh(SPHERE, new MeshBasicMaterial()) });
tag("plane", { create: () => new Mesh(PLANE, new MeshBasicMaterial({ side: DoubleSide })) });
