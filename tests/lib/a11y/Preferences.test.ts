import { describe, expect, test } from "vitest";
import { type PreferenceSources, Preferences } from "../../../lib/a11y/Preferences";

/** A browser that answers yes to the given media queries, with a storage that starts as given. */
function browser(queriesThatMatch: string[] = [], stored: string | null = null) {
  const saved = { value: stored };
  const sources: PreferenceSources = {
    matches: (query) => queriesThatMatch.some((part) => query.includes(part)),
    storage: {
      getItem: () => saved.value,
      setItem: (_key, value) => {
        saved.value = value;
      },
    },
  };
  return { sources, saved };
}

describe("Preferences", () => {
  test("with nothing asked for, every choice is off", () => {
    const prefers = new Preferences(browser().sources);
    expect(prefers).toMatchObject({
      reducedMotion: false,
      moreContrast: false,
      moveButtons: false,
    });
  });

  test("each choice starts from what the browser says", () => {
    expect(new Preferences(browser(["prefers-reduced-motion"]).sources).reducedMotion).toBe(true);
    expect(new Preferences(browser(["prefers-contrast"]).sources).moreContrast).toBe(true);
    // Forced colours is a request for contrast too.
    expect(new Preferences(browser(["forced-colors"]).sources).moreContrast).toBe(true);
    expect(new Preferences(browser(["pointer: coarse"]).sources).moveButtons).toBe(true);
  });

  test("a choice the reader made is kept for the next visit, over the browser's setting", () => {
    const { sources } = browser(["prefers-reduced-motion"]);
    new Preferences(sources).set("reducedMotion", false);
    const nextVisit = new Preferences(sources);
    expect(nextVisit.reducedMotion).toBe(false);
    // A choice never made still follows the browser.
    expect(nextVisit.moreContrast).toBe(false);
  });

  test("set announces a change once, and not when nothing changed", () => {
    const prefers = new Preferences(browser().sources);
    let heard = 0;
    prefers.on("change", () => heard++);
    prefers.set("moveButtons", true);
    prefers.set("moveButtons", true);
    expect(heard).toBe(1);
    expect(prefers.moveButtons).toBe(true);
  });

  test("a failed storage write still applies and announces the choice", () => {
    const prefers = new Preferences({
      matches: () => false,
      storage: {
        getItem: () => null,
        setItem: () => {
          throw new Error("storage quota exceeded");
        },
      },
    });
    let heard = false;
    prefers.on("change", () => {
      heard = prefers.moreContrast;
    });
    expect(() => prefers.set("moreContrast", true)).not.toThrow();
    expect(heard).toBe(true);
  });

  test("only boolean stored choices override browser preferences", () => {
    const prefers = new Preferences(
      browser(
        ["prefers-reduced-motion"],
        '{"reducedMotion":"false","moreContrast":false,"moveButtons":1}',
      ).sources,
    );
    expect(prefers.reducedMotion).toBe(true);
    expect(prefers.moreContrast).toBe(false);
    expect(prefers.moveButtons).toBe(false);
  });

  test("storage that is missing, refuses, or holds rubbish does not break anything", () => {
    expect(new Preferences({ matches: () => false, storage: null }).reducedMotion).toBe(false);
    expect(new Preferences(browser([], "not json").sources).reducedMotion).toBe(false);
    const refusing: PreferenceSources = {
      matches: () => true,
      storage: {
        getItem: () => {
          throw new Error("storage is disabled");
        },
        setItem: () => {},
      },
    };
    expect(new Preferences(refusing).reducedMotion).toBe(true);
  });
});
