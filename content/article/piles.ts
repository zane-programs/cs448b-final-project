// drops round items into a box with real physics and lets a mouse drag them around

export interface PileOptions {
  box: HTMLElement;
  nodes: HTMLElement[];
  width: number;
  height: number;
  radius: number;
  still: boolean;
}

export async function dropPile({ box, nodes, width, height, radius, still }: PileOptions) {
  const { default: Matter } = await import("matter-js");
  const { Engine, Bodies, Body, Composite, Constraint, Sleeping } = Matter;

  const engine = Engine.create({ enableSleeping: true });
  engine.gravity.y = 1.3;
  const wall = 60;
  Composite.add(engine.world, [
    Bodies.rectangle(width / 2, height + wall / 2, width + 2 * wall, wall, { isStatic: true }),
    Bodies.rectangle(-wall / 2, height / 2 - 2000, wall, height + 5000, { isStatic: true }),
    Bodies.rectangle(width + wall / 2, height / 2 - 2000, wall, height + 5000, { isStatic: true }),
  ]);

  // a fixed seed so the same data always lands the same way
  let seed = 7 + nodes.length;
  const random = () => {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  };
  const bodies = nodes.map((_, i) => {
    const x = radius + random() * (width - 2 * radius);
    const body = Bodies.circle(x, -radius - i * radius * 0.8, radius * 0.82, {
      restitution: 0.15,
      friction: 0.6,
      frictionAir: 0.015,
    });
    Body.setAngle(body, (random() - 0.5) * 1.4);
    return body;
  });
  Composite.add(engine.world, bodies);

  function draw() {
    bodies.forEach((body, i) => {
      const { x, y } = body.position;
      nodes[i].style.transform =
        `translate(${x - radius}px, ${y - radius}px) rotate(${body.angle}rad)`;
    });
  }

  let frame = 0;
  let grab: Matter.Constraint | null = null;
  function tick() {
    Engine.update(engine, 1000 / 60);
    draw();
    frame = grab || bodies.some((body) => !body.isSleeping) ? requestAnimationFrame(tick) : 0;
  }
  function run() {
    if (!frame) frame = requestAnimationFrame(tick);
  }

  const at = (event: PointerEvent) => {
    const rect = box.getBoundingClientRect();
    return { x: event.clientX - rect.left, y: event.clientY - rect.top };
  };
  nodes.forEach((node, i) => {
    node.addEventListener("pointerdown", (event) => {
      // touch is left alone so a swipe over the pile still scrolls the page
      if (event.pointerType === "touch") return;
      event.preventDefault();
      const point = at(event);
      const body = bodies[i];
      grab = Constraint.create({
        pointA: point,
        bodyB: body,
        pointB: { x: point.x - body.position.x, y: point.y - body.position.y },
        stiffness: 0.12,
        damping: 0.2,
        length: 0,
      });
      Composite.add(engine.world, grab);
      for (const each of bodies) Sleeping.set(each, false);
      node.setPointerCapture(event.pointerId);
      run();
    });
    node.addEventListener("pointermove", (event) => {
      if (grab && node.hasPointerCapture(event.pointerId)) grab.pointA = at(event);
    });
    const release = () => {
      if (!grab) return;
      Composite.remove(engine.world, grab);
      grab = null;
    };
    node.addEventListener("pointerup", release);
    node.addEventListener("pointercancel", release);
  });

  // the drop starts when the pile scrolls into view
  let observer: IntersectionObserver | undefined;
  if (still) {
    for (let step = 0; step < 1500; step++) Engine.update(engine, 1000 / 60);
    draw();
  } else {
    draw();
    observer = new IntersectionObserver(
      (entries) => {
        if (!entries.some((entry) => entry.isIntersecting)) return;
        observer?.disconnect();
        run();
      },
      { threshold: 0.2 },
    );
    observer.observe(box);
  }

  return () => {
    cancelAnimationFrame(frame);
    observer?.disconnect();
    Engine.clear(engine);
  };
}
