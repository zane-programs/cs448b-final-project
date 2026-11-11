import { readFile } from "node:fs/promises";
import { expect, test } from "vitest";
import { Data } from "../../../src/data/Data";

// What the pipeline's generated data-types.ts would say about the fixture tables.
interface CoverageRow {
  month: string;
  hall: string;
  n_services: number;
  open: boolean;
  sources: string[];
  note: string | null;
}
interface FixtureTables {
  coverage_rows: CoverageRow;
  coverage_columns: CoverageRow;
  file_missing: CoverageRow;
}

const baseUrl = new URL("../../fixtures/data/", import.meta.url).href;

/** Reads fixtures from disk and records every URL asked for. */
function fixtureData() {
  const fetched: string[] = [];
  const data = new Data<FixtureTables>(baseUrl, async (url) => {
    fetched.push(url.slice(baseUrl.length));
    return JSON.parse(await readFile(new URL(url), "utf8"));
  });
  return { data, fetched };
}

const expectedRows: CoverageRow[] = [
  {
    month: "2025-09",
    hall: "Arrillaga",
    n_services: 88,
    open: true,
    sources: ["stanfood"],
    note: null,
  },
  {
    month: "2025-10",
    hall: "Arrillaga",
    n_services: 93,
    open: true,
    sources: ["stanfood", "nutrislice"],
    note: "menu gap on 10-14",
  },
  { month: "2025-11", hall: "Wilbur", n_services: 0, open: false, sources: [], note: null },
];

test("a rows table and a columns table come back as the same row objects", async () => {
  const { data } = fixtureData();
  expect(await data.table("coverage_rows")).toEqual(expectedRows);
  expect(await data.table("coverage_columns")).toEqual(expectedRows);
});

test("the catalog and each table file are fetched once, however often they are asked for", async () => {
  const { data, fetched } = fixtureData();
  await Promise.all([data.table("coverage_rows"), data.table("coverage_rows"), data.catalog()]);
  await data.table("coverage_columns");
  await data.table("coverage_rows");
  expect(fetched.sort()).toEqual(["catalog.json", "coverage_columns.json", "coverage_rows.json"]);
});

test("asking twice for a table gives the same array", async () => {
  const { data } = fixtureData();
  expect(await data.table("coverage_columns")).toBe(await data.table("coverage_columns"));
});

test("a table the catalog does not list rejects with its name", async () => {
  const { data } = fixtureData();
  // @ts-expect-error: with generated types, an unknown table name is a compile error too
  await expect(data.table("no_such_table")).rejects.toThrow(/"no_such_table".*not listed/);
});

test("a listed table whose file fails to load rejects with its name", async () => {
  const { data } = fixtureData();
  await expect(data.table("file_missing")).rejects.toThrow(/"file_missing"/);
});

test("the catalog is returned as published", async () => {
  const { data } = fixtureData();
  const catalog = await data.catalog();
  expect(catalog.snapshot.id).toBe("fixture00000");
  expect(catalog.tables.coverage_columns?.shape).toBe("columns");
});
