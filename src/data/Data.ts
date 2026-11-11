// Reads the tables the data pipeline wrote to public/data/. catalog.json says which file holds
// each table and whether it is stored as rows or as columns.

import type { Tables } from "./data-types";

/**
 * `T` maps table names to row types. The app uses `Tables`, which the pipeline generates
 * (data-types.ts); tests pass their own.
 */
export class Data<T = Tables> {
  private readonly baseUrl: string;
  private readonly fetchJson: (url: string) => Promise<unknown>;
  private catalogRequest: Promise<Catalog> | undefined;
  private readonly tableRequests = new Map<string, Promise<unknown>>();

  /**
   * `baseUrl` is the folder holding catalog.json and the table files, with a trailing slash.
   * `fetchJson` can be replaced so that tests read fixtures from disk.
   */
  constructor(baseUrl: string, fetchJson: (url: string) => Promise<unknown> = fetchJsonOverHttp) {
    this.baseUrl = baseUrl;
    this.fetchJson = fetchJson;
  }

  /** catalog.json: what the tables are, where they came from, and the credits. Fetched once. */
  catalog(): Promise<Catalog> {
    this.catalogRequest ??= this.fetchJson(`${this.baseUrl}catalog.json`) as Promise<Catalog>;
    return this.catalogRequest;
  }

  /** Fetches once and caches. Always returns row objects, whatever the table's shape on disk. */
  table<Name extends keyof T & string>(name: Name): Promise<T[Name][]> {
    let rows = this.tableRequests.get(name);
    if (!rows) {
      rows = this.load(name).catch((cause) => {
        throw new Error(`data: could not load table "${name}": ${cause.message}`, { cause });
      });
      this.tableRequests.set(name, rows);
    }
    return rows as Promise<T[Name][]>;
  }

  private async load(name: string): Promise<unknown> {
    const entry = (await this.catalog()).tables[name];
    if (!entry) throw new Error("it is not listed in catalog.json");
    const json = await this.fetchJson(this.baseUrl + entry.file);
    return entry.shape === "columns" ? columnsToRows(json as Record<string, unknown[]>) : json;
  }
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

// ---- What catalog.json holds. Mirrors docs/data-pipeline.md §8.2; change both together.

/** How a column's values came to be: read from a source, computed, guessed, or labelled. */
export type Provenance = "observed" | "derived" | "inferred" | "annotated";

export interface Catalog {
  catalog_version: 1;
  snapshot: {
    /** What the site prints to say which data it shows. */
    id: string;
    inputs_sha256: string;
    reference_sha256: string;
    sources: CatalogSource[];
    annotations: CatalogAnnotation[];
    unified: {
      offerings: number;
      services: number;
      dishes: number;
      first_date: string;
      last_date: string;
      defects_applied: Record<string, number>;
    };
  };
  /** One sentence per class, for display. */
  provenance_classes: Record<Provenance, string>;
  tables: Record<string, CatalogTable>;
}

export interface CatalogSource {
  source: string;
  tier: number;
  kind: string;
  priority: number;
  files: number;
  bytes: number;
  first_date: string;
  last_date: string;
  rows_ingested: number;
  rows_in_unified: number;
  /** Credit link text and target. */
  name: string;
  author: string | null;
  url: string | null;
  /** The full credit sentence, for plain-text contexts. */
  attribution: string;
}

export interface CatalogAnnotation {
  variable: string;
  files: { file: string; sha256: string; rows: number }[];
  class: Provenance;
  method_share_of_offerings: Record<string, number>;
  attribution: string;
}

export interface CatalogTable {
  file: string;
  sha256: string;
  bytes: number;
  grain: string;
  scope: string;
  /** rows: [{col: value}, …]. columns: {col: [values…]}. table() returns rows either way. */
  shape: "rows" | "columns";
  row_count: number;
  first_date: string | null;
  last_date: string | null;
  columns: CatalogColumn[];
}

export interface CatalogColumn {
  name: string;
  type: "string" | "number" | "boolean" | "string[]";
  nullable: boolean;
  provenance: Provenance;
  description: string;
}
