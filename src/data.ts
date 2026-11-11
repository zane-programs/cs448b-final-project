// Loads the tables the data pipeline wrote to public/data/ (docs/architecture.md §8). The catalog
// says which file holds each table and whether it is stored as rows or as columns.

import type { Tables } from "./engine/data-types";
import type { Catalog, Data } from "./types";

/**
 * `baseUrl` is the folder holding catalog.json and the table files, with a trailing slash.
 * `fetchJson` is injectable so tests can read fixtures from disk.
 */
export function createData<T = Tables>(
  baseUrl: string,
  fetchJson: (url: string) => Promise<unknown> = fetchJsonOverHttp,
): Data<T> {
  let catalog: Promise<Catalog> | undefined;
  const tables = new Map<string, Promise<unknown>>();

  const getCatalog = () => (catalog ??= fetchJson(`${baseUrl}catalog.json`) as Promise<Catalog>);

  async function load(name: string) {
    const entry = (await getCatalog()).tables[name];
    if (!entry) throw new Error("it is not listed in catalog.json");
    const json = await fetchJson(baseUrl + entry.file);
    return entry.shape === "columns" ? columnsToRows(json as Record<string, unknown[]>) : json;
  }

  return {
    catalog: getCatalog,
    table(name) {
      let rows = tables.get(name);
      if (!rows) {
        rows = load(name).catch((cause) => {
          throw new Error(`data: could not load table "${name}": ${cause.message}`, { cause });
        });
        tables.set(name, rows);
      }
      return rows as Promise<T[typeof name][]>;
    },
  };
}

/** {a: [1, 2], b: ["x", "y"]} → [{a: 1, b: "x"}, {a: 2, b: "y"}] */
function columnsToRows(columns: Record<string, unknown[]>): Record<string, unknown>[] {
  const entries = Object.entries(columns);
  const length = entries[0]?.[1].length ?? 0;
  return Array.from({ length }, (_, i) => Object.fromEntries(entries.map(([k, v]) => [k, v[i]])));
}

async function fetchJsonOverHttp(url: string): Promise<unknown> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
  return response.json();
}
