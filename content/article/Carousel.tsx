"use client";

import { Children, type CSSProperties, type ReactNode, useEffect, useRef, useState } from "react";
import "./carousel.css";

// a strip of slides of any kind that is swiped or stepped through with the two arrows
export default function Carousel({
  label,
  width = "wide",
  children,
}: {
  label: string;
  width?: "text" | "wide" | "page";
  children: ReactNode;
}) {
  const strip = useRef<HTMLUListElement>(null);
  const slides = Children.toArray(children);
  const count = slides.length;
  const [first, setFirst] = useState(0);
  const [inView, setInView] = useState(1);
  const [atEnd, setAtEnd] = useState(count <= 1);

  // read from the layout so the css alone decides how many slides fit
  const measure = () => {
    const el = strip.current;
    const one = el?.firstElementChild;
    if (!el || !one) return;
    const gap = Number.parseFloat(getComputedStyle(el).columnGap) || 0;
    const step = one.getBoundingClientRect().width + gap;
    const fit = Math.max(1, Math.floor((el.clientWidth + gap + 1) / step));
    const end = el.scrollLeft + el.clientWidth >= el.scrollWidth - 1;
    setInView(Math.min(fit, count));
    setAtEnd(end);
    setFirst(
      end ? Math.max(0, count - fit) : Math.min(count - 1, Math.round(el.scrollLeft / step)),
    );
  };

  useEffect(() => {
    measure();
    const el = strip.current;
    if (!el) return;
    const watcher = new ResizeObserver(measure);
    watcher.observe(el);
    return () => watcher.disconnect();
  });

  const go = (to: number) => {
    const el = strip.current;
    const target = el?.children[Math.max(0, Math.min(count - 1, to))] as HTMLElement | undefined;
    const start = el?.firstElementChild as HTMLElement | undefined;
    if (!el || !target || !start) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    el.scrollTo({
      left: target.offsetLeft - start.offsetLeft,
      behavior: still ? "auto" : "smooth",
    });
  };

  // the counter counts what one press of an arrow moves which is a pair when two slides show
  const pages = Math.ceil(count / inView);
  const page = atEnd ? pages : Math.floor(first / inView) + 1;
  const arrow = (by: -1 | 1) => {
    const off = by < 0 ? first === 0 : atEnd;
    return (
      <button
        type="button"
        className="carousel-arrow"
        data-side={by < 0 ? "left" : "right"}
        aria-label={by < 0 ? "Previous" : "Next"}
        aria-disabled={off}
        onClick={() => !off && go(first + by * inView)}
      >
        <svg viewBox="0 0 16 16" aria-hidden="true">
          <path d={by < 0 ? "M10 3 5 8l5 5" : "M6 3l5 5-5 5"} />
        </svg>
      </button>
    );
  };

  return (
    <section
      className="carousel"
      data-width={width}
      aria-roledescription="carousel"
      aria-label={label}
      style={{ "--slides": count } as CSSProperties}
    >
      <div className="carousel-view">
        {arrow(-1)}
        <ul className="carousel-strip" ref={strip} onScroll={measure}>
          {slides.map((slide, i) => (
            <li
              key={i}
              className="carousel-slide"
              aria-roledescription="slide"
              aria-label={`${i + 1} of ${count}`}
            >
              {slide}
            </li>
          ))}
        </ul>
        {arrow(1)}
      </div>
      <p className="carousel-count" aria-live="polite" aria-atomic="true">
        {page} / {pages}
      </p>
    </section>
  );
}
