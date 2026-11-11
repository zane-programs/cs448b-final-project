// Loads the tables the data pipeline wrote to public/data/ (docs/architecture.md §8). Lane D.

import type { Tables } from "./data-types";
import type { Data } from "./types";

/**
 * `baseUrl` is the folder holding catalog.json and the table files, with a trailing slash.
 * `fetchJson` is injectable so tests can read fixtures from disk.
 */
export function createData<T = Tables>(
  _baseUrl: string,
  _fetchJson?: (url: string) => Promise<unknown>,
): Data<T> {
  throw new Error("not implemented: createData (Lane D)");
}
