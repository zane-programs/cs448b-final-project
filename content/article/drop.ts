import type Matter from "matter-js";
import type { Outline, Spot } from "./piles";

// a body is a little smaller than its subject so neighbours touch
const FIT = 0.94;

// the most a rubber band stretches: the further the hand goes the less it gives and it never gets there
export const STRETCH = 48;
const give = (past: number) => (STRETCH * past) / (past + STRETCH);
// how hard a band pulls a cut-out back in: by how far it is out and never less than the nudge
const PUSH = 0.0001;
const NUDGE = 0.002;
// let go past an edge a cut-out flies back with this speed for each px the hand was past it
const FLING = 0.1;
const FASTEST = 26;
// how much of its speed a cut-out keeps when it bounces off a wall or the ceiling
const BOUNCE = 0.75;
// and off the floor or another cut-out
const SPRING = 0.6;
// the walls are a collision group of their own so one cut-out can be let through them
const WALL = 2;
const ALL = 0xffffffff;

interface Piece {
  node: HTMLElement;
  body: Matter.Body;
  radius: number;
  target: number;
}

// one pile with physics where each body is a box the shape of the subject of its picture
// the floor is at y 0 and up is negative
// the pile lies between two walls and under a ceiling that a fast cut-out bounces off
// a cut-out in the hand goes through them on a rubber band and flies back when let go
export async function pileWorld(box: HTMLElement, width: number, height: number, still: boolean) {
  const { default: Matter } = await import("matter-js");
  const { Engine, Bodies, Body, Composite, Constraint, Sleeping } = Matter;

  const engine = Engine.create({ enableSleeping: true });
  engine.gravity.y = 1.3;
  // the ceiling lies under the top of the box so a cut-out pulled past it stays in view
  const top = STRETCH - height;
  const wall = { isStatic: true, collisionFilter: { category: WALL } };
  Composite.add(engine.world, [
    Bodies.rectangle(0, 30, 20000, 60, { isStatic: true }),
    Bodies.rectangle(-30, -2000, 60, 6000, wall),
    Bodies.rectangle(width + 30, -2000, 60, 6000, wall),
  ]);

  let pieces: Piece[] = [];
  let frame = 0;
  let grab: Matter.Constraint | null = null;

  function resize(piece: Piece, radius: number) {
    Body.scale(piece.body, radius / piece.radius, radius / piece.radius);
    piece.radius = radius;
  }
  // the node already has its new size and is scaled back to what its body has reached so far
  function draw() {
    for (const { node, body, radius, target } of pieces) {
      const { x, y } = body.position;
      node.style.transform = `translate(${x}px, ${y}px) rotate(${body.angle}rad) scale(${radius / target})`;
    }
  }
  function advance() {
    for (const { body } of pieces) {
      if (body.isSleeping) continue;
      // the bounds of a moving cut-out already reach as far as it will move in this step
      const { min, max } = body.bounds;
      const past = Math.max(0, -min.x) - Math.max(0, max.x - width);
      // the walls let a cut-out through while it is held and until it is back between them
      const held = grab?.bodyB === body;
      if (held || body.position.x < 0 || body.position.x > width)
        body.collisionFilter.mask = ALL ^ WALL;
      else if (Math.abs(past) < 2) body.collisionFilter.mask = ALL;
      const loose = body.collisionFilter.mask !== ALL;
      // only a cut-out the walls let through is pulled or one that leans on a wall would never rest
      if (loose && !held && past) {
        const pull = (past * PUSH + Math.sign(past) * NUDGE) * body.mass;
        Body.applyForce(body, body.position, { x: pull, y: 0 });
      }
      // a fast cut-out is turned around here because it would be deep in a wall before the engine noticed
      const v = Body.getVelocity(body);
      const side = !loose && ((past > 0 && v.x < -2) || (past < 0 && v.x > 2));
      // the ceiling also turns one the walls let through or a hard throw would leave the box
      const up = !held && min.y < top && v.y < -2;
      if (side || up) {
        Body.setVelocity(body, { x: side ? -v.x * BOUNCE : v.x, y: up ? -v.y * BOUNCE : v.y });
      }
    }
    Engine.update(engine, 1000 / 60);
  }
  // a cut-out moves a fifth of the way to its new size with every step
  function step() {
    const resizing = pieces.filter((piece) => piece.radius !== piece.target);
    for (const piece of resizing) {
      const left = piece.target - piece.radius;
      resize(piece, Math.abs(left) < 0.5 ? piece.target : piece.radius + left * 0.2);
    }
    // a sleeping neighbour would not notice that the cut-out under it shrank
    if (resizing.length > 0) for (const { body } of pieces) Sleeping.set(body, false);
    advance();
  }
  // :hover only changes when the mouse moves so the pile marks the cut-out under the mouse itself
  // and tells the figure with an over and an out event on the node
  let mouse: { x: number; y: number } | null = null;
  let over: HTMLElement | null = null;
  function under() {
    const held = pieces.find(({ body }) => body === grab?.bodyB);
    if (held) return held.node;
    const node =
      mouse && document.elementFromPoint(mouse.x, mouse.y)?.closest<HTMLElement>(".heap-item");
    return node && box.contains(node) ? node : null;
  }
  function hover() {
    const node = under();
    if (node === over) return;
    over?.removeAttribute("data-over");
    // a node a filter took away still has the listeners of the figure from before the filter
    if (over?.isConnected) over.dispatchEvent(new Event("out"));
    over = node;
    over?.setAttribute("data-over", "");
    over?.dispatchEvent(new Event("over"));
  }
  // one engine step per 120th of a second so the pile falls as fast on a 60hz screen as on a 120hz one
  const PACE = 1000 / 120;
  let before = 0;
  let owed = 0;
  function tick(now: number) {
    owed = Math.min(owed + (before ? now - before : PACE), 4 * PACE);
    before = now;
    for (; owed >= PACE; owed -= PACE) step();
    // before the draw the browser still has the last frame laid out so the hit test costs little
    if (mouse) hover();
    draw();
    const busy =
      grab || pieces.some(({ body, radius, target }) => !body.isSleeping || radius !== target);
    frame = busy ? requestAnimationFrame(tick) : 0;
    if (!frame) before = 0;
  }
  function run() {
    if (!frame) frame = requestAnimationFrame(tick);
  }

  // how far the hand is past the walls and the ceiling
  let pull = { x: 0, y: 0 };
  // where the hand holds a cut-out: past an edge the band lets it follow less and less
  const at = (event: PointerEvent) => {
    const rect = box.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = Math.min(event.clientY - rect.bottom, 0);
    pull = { x: x - Math.max(0, Math.min(x, width)), y: Math.min(y - top, 0) };
    return {
      x: x - pull.x + Math.sign(pull.x) * give(Math.abs(pull.x)),
      y: y - pull.y - give(-pull.y),
    };
  };
  let from = { x: 0, y: 0 };
  let dragged = false;
  // let go past an edge a cut-out flies back the way the hand came, faster the further it was
  function release() {
    if (!grab) return;
    const far = Math.hypot(pull.x, pull.y);
    const speed = Math.min(far * FLING, FASTEST);
    if (far > 0 && grab.bodyB && !still) {
      Body.setVelocity(grab.bodyB, { x: (-pull.x / far) * speed, y: (-pull.y / far) * speed });
    }
    pull = { x: 0, y: 0 };
    Composite.remove(engine.world, grab);
    grab = null;
  }
  function listen({ node, body }: Piece) {
    node.addEventListener("pointerdown", (event) => {
      // a finger scrolls the page unless the reader has turned dragging on for the figure
      if (event.pointerType === "touch" && !box.closest("[data-drag]")) return;
      event.preventDefault();
      release();
      const point = at(event);
      from = point;
      dragged = false;
      grab = Constraint.create({
        pointA: point,
        bodyB: body,
        pointB: { x: point.x - body.position.x, y: point.y - body.position.y },
        stiffness: 0.12,
        damping: 0.2,
        length: 0,
      });
      Composite.add(engine.world, grab);
      for (const each of pieces) Sleeping.set(each.body, false);
      node.setPointerCapture(event.pointerId);
      run();
    });
    node.addEventListener("pointermove", (event) => {
      if (!grab || !node.hasPointerCapture(event.pointerId)) return;
      const point = at(event);
      grab.pointA = point;
      if (Math.hypot(point.x - from.x, point.y - from.y) > 5) dragged = true;
    });
    // the hold ends when the capture does because the pointerup itself can go to another element
    node.addEventListener("lostpointercapture", release);
  }
  const track = (event: PointerEvent) => {
    if (event.pointerType === "touch") return;
    mouse = { x: event.clientX, y: event.clientY };
    hover();
  };
  box.addEventListener("pointermove", track);
  // a scroll can also bring the pile back under a mouse that stays still
  box.addEventListener("pointerenter", track);
  box.addEventListener("pointerleave", () => {
    mouse = null;
    hover();
  });
  // a scroll moves the pile under a mouse that stays still
  addEventListener("scroll", hover, { capture: true, passive: true });

  // a drag ends in a click on the same node and that click should not select it
  box.addEventListener(
    "click",
    (event) => {
      if (dragged) event.stopPropagation();
      dragged = false;
    },
    true,
  );

  // nothing falls until the pile is on screen
  let seen = false;
  const observer = new IntersectionObserver(
    (entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return;
      observer.disconnect();
      seen = true;
      run();
    },
    { threshold: 0.2 },
  );
  if (!still) observer.observe(box);

  return {
    // a new node falls in from above and a node from before grows or shrinks where it lies
    set(nodes: HTMLElement[], radii: number[], outlines: Outline[], spots: Spot[]) {
      const old = new Map(pieces.map((piece) => [piece.node, piece]));
      const ceiling = Math.max(0, ...pieces.map(({ body, radius }) => radius - body.position.y));
      pieces = nodes.map((node, i) => {
        const had = old.get(node);
        node.style.setProperty("--side", `${radii[i] * 2}px`);
        if (had) {
          old.delete(node);
          had.target = radii[i];
          return had;
        }
        const { x, y } = spots[i];
        const wide = outlines[i].w * radii[i] * 2 * FIT;
        const tall = outlines[i].h * radii[i] * 2 * FIT;
        const start = Math.min(-ceiling - y * 2 - radii[i], -height - tall);
        const body = Bodies.rectangle(x, start, wide, tall, {
          chamfer: { radius: Math.min(wide, tall) * 0.3 },
          restitution: SPRING,
          friction: 0.6,
          frictionAir: 0.015,
        });
        Body.setAngle(body, i % 2 ? 0.6 : -0.6);
        Composite.add(engine.world, body);
        const piece = { node, body, radius: radii[i], target: radii[i] };
        listen(piece);
        return piece;
      });
      for (const { body } of old.values()) Composite.remove(engine.world, body);
      for (const piece of pieces) Sleeping.set(piece.body, false);
      // with reduced motion the pile is worked out at rest and drawn once
      if (still) {
        for (const piece of pieces) resize(piece, piece.target);
        for (let n = 0; n < 900 && pieces.some(({ body }) => !body.isSleeping); n++) advance();
      }
      draw();
      if (seen) run();
    },
    stop() {
      removeEventListener("scroll", hover, true);
      cancelAnimationFrame(frame);
      observer.disconnect();
      Engine.clear(engine);
    },
  };
}
