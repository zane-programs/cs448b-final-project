import { type Dispatch, dispatch } from "d3";

/**
 * Something that announces events. This is d3.dispatch with a class around it, so `.on()` works
 * as it does on d3.zoom() or d3.brush():
 *
 *   bars.on("hover", (id) => …)          sets the listener for "hover"
 *   bars.on("hover.legend", (id) => …)   adds a second one, under its own name
 *   bars.on("hover.legend", null)        removes that one
 *
 * `Events` maps each event name to the one value its listeners receive, so a misspelled name or a
 * listener expecting the wrong value is a compile error:
 *
 *   class Bars extends Emitter<{ hover: string | null }> {
 *     constructor() { super("hover"); }
 *   }
 */
export class Emitter<Events extends Record<string, unknown>> {
  private readonly dispatcher: Dispatch<object>;

  /** `names` lists every event this object can announce: the keys of `Events`. */
  constructor(...names: (keyof Events & string)[]) {
    this.dispatcher = dispatch(...names);
  }

  on<Name extends keyof Events & string>(
    name: Name | `${Name}.${string}`,
    listener: ((value: Events[Name]) => void) | null,
  ): this {
    // `as string`: d3's typings work the event name out of a literal, and `name` is generic here.
    this.dispatcher.on(name as string, listener);
    return this;
  }

  protected emit<Name extends keyof Events & string>(name: Name, value: Events[Name]): void {
    this.dispatcher.call(name, this, value);
  }
}
