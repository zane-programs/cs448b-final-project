"use client";

import { Children, isValidElement, type ReactNode, useEffect, useRef } from "react";
import { useStore } from "zustand";
import type { State } from "./state";

/**
 * A figure that stays in view while a column of text steps scrolls past it.
 *
 *     export const step = defineState(0)
 *
 *     <Scrolly of={step}>
 *       <Sticky>
 *         <D3 alt="…">{…}</D3>
 *       </Sticky>
 *       <Step>First…</Step>
 *       <Step>Second…</Step>
 *     </Scrolly>
 *
 * `of` receives the index of the step the reader is at. The page scroll is never captured or
 * changed: the figure is held by CSS `position: sticky`, and the code below only reads where
 * the steps are as the reader scrolls.
 */
export function Scrolly({ of, children }: { of: State<number>; children: ReactNode }) {
  const root = useRef<HTMLDivElement>(null);
  const current = useStore(of);

  const parts = Children.toArray(children);
  const isSticky = (part: ReactNode) => isValidElement(part) && part.type === Sticky;

  useEffect(() => {
    const element = root.current;
    if (!element) return;
    const steps = Array.from(element.querySelectorAll("[data-step]"));
    let frame = 0;

    // The current step is the last one whose top has passed a line 60% of the way down the
    // window. Working it out from positions (not from "which step just crossed the line")
    // stays right after a fast fling or a jump to another part of the page.
    function measure() {
      frame = 0;
      const line = window.innerHeight * 0.6;
      let index = 0;
      steps.forEach((step, i) => {
        if (step.getBoundingClientRect().top <= line) index = i;
      });
      of.setState(index);
    }
    // At most one measurement per frame, however many scroll events arrive.
    function onScroll() {
      if (frame === 0) frame = requestAnimationFrame(measure);
    }
    function listen(on: boolean) {
      // A passive listener can read the scroll position but cannot block or change scrolling.
      if (on) window.addEventListener("scroll", onScroll, { passive: true });
      else window.removeEventListener("scroll", onScroll);
      if (on) window.addEventListener("resize", onScroll);
      else window.removeEventListener("resize", onScroll);
    }

    // Only listen while the block is on screen.
    const observer = new IntersectionObserver(([entry]) => {
      listen(entry.isIntersecting);
      if (entry.isIntersecting) measure();
    });
    observer.observe(element);

    return () => {
      observer.disconnect();
      listen(false);
      cancelAnimationFrame(frame);
    };
  }, [of]);

  // Mark the current step so CSS can set it apart from the others.
  useEffect(() => {
    const steps = root.current?.querySelectorAll("[data-step]") ?? [];
    steps.forEach((step, index) => {
      step.toggleAttribute("data-current", index === current);
    });
  }, [current]);

  return (
    <div ref={root} className="scrolly" data-width="page">
      <div className="scrolly-sticky">{parts.filter(isSticky)}</div>
      <div className="scrolly-steps">{parts.filter((part) => !isSticky(part))}</div>
    </div>
  );
}

/** The part of a Scrolly that stays in view. Put the figure here. */
export function Sticky({ children }: { children: ReactNode }) {
  return <>{children}</>;
}

/** One block of text in a Scrolly. */
export function Step({ children }: { children: ReactNode }) {
  return (
    <div className="scrolly-step" data-step>
      {children}
    </div>
  );
}
