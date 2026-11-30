# cs448b-final-project

An interactive explainer article for Stanford CS 448B (Autumn 2026), by Zane St. John.
One MDX file with D3 figures written inline, built to a static site.

```bash
just install
just dev        # http://localhost:3000, and /example/ for the feature demo
just check      # lint, types, tests, build
```

The article is `content/article/index.mdx`. How to write it: [docs/AUTHORING.md](docs/AUTHORING.md).

## The data

The article is about Stanford dining-hall menus. A Python pipeline in `tools/pipeline/` turns
raw menus (this project's own hourly captures of the official site, other students' scrapes,
and two student apps' archives) into unified tables and the small JSON files the article loads.
The raw inputs are tracked in `data/` so they can be inspected: start at
[data/README.md](data/README.md) and [tools/pipeline/README.md](tools/pipeline/README.md).

The whole menu history is also one flat file, `public/data/all_dishes.csv`: one row per dish,
hall, meal and date, with what the halls labelled and what this project inferred from the
ingredients. [docs/all-dishes-csv.md](docs/all-dishes-csv.md) describes every column and the
marker `__ZMD`, which means "no value is available" and must never be read as false or zero.

```bash
just data-sync    # copy new menus from the laptop's collector folder into data/sources/
just data-build   # rebuild the tables (data/build/) and the article's files (public/data/, incl. all_dishes.csv)
just data-test    # the pipeline's tests
```

These need [uv](https://docs.astral.sh/uv/); the site itself does not.

Built with Next.js (static export), MDX, D3, Zustand, Tailwind CSS. Earlier work on this
project is on the `v1-d3-scene` branch.
