import type { Object3D } from "three";

/**
 * The models a scene has loaded, by address, so that a file is fetched once however many
 * <model href="…"> nodes name it.
 */
export class ModelCache {
  private readonly fetchModel: (url: string) => Promise<Object3D>;
  private readonly resolve: (href: string) => string;
  private readonly loaded = new Map<string, Object3D>();
  private readonly loading = new Map<string, Promise<Object3D>>();

  /**
   * `fetchModel` reads one file. `resolve` turns an href as written ("./models/tray.glb") into the
   * full address the cache is keyed by, so two spellings of one file share an entry.
   */
  constructor(
    fetchModel: (url: string) => Promise<Object3D>,
    resolve: (href: string) => string = (href) => href,
  ) {
    this.fetchModel = fetchModel;
    this.resolve = resolve;
  }

  /** Records a model that has already been loaded (the ones scene.json lists). */
  add(href: string, model: Object3D): void {
    this.loaded.set(this.resolve(href), model);
  }

  /** The model at `href` if it has arrived, else undefined. */
  get(href: string): Object3D | undefined {
    return this.loaded.get(this.resolve(href));
  }

  /** The model at `href`, fetching it if nobody has asked for it before. */
  load(href: string): Promise<Object3D> {
    const url = this.resolve(href);
    const ready = this.loaded.get(url);
    if (ready) return Promise.resolve(ready);
    const pending = this.loading.get(url);
    if (pending) return pending;

    const fetching = this.fetchModel(url).then(
      (model) => {
        this.loaded.set(url, model);
        this.loading.delete(url);
        return model;
      },
      (reason: unknown) => {
        this.loading.delete(url); // forgotten, so setting the href again tries again
        throw reason;
      },
    );
    this.loading.set(url, fetching);
    return fetching;
  }
}
