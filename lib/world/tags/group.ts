import { Group } from "three";
import { tag } from "../tags";

/** <group>: draws nothing itself; it places and holds other nodes. Anchors are groups. */
tag("group", {
  create: () => new Group(),
  children: true,
});
