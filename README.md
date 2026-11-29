# cs448b-final-project

An interactive explainer article for Stanford CS 448B (Autumn 2026), by Zane St. John.
One MDX file with D3 figures written inline, built to a static site.

```bash
just install
just dev        # http://localhost:3000, and /example/ for the feature demo
just check      # lint, types, tests, build
```

The article is `content/article/index.mdx`. How to write it: [docs/AUTHORING.md](docs/AUTHORING.md).

Built with Next.js (static export), MDX, D3, Zustand, Tailwind CSS. Earlier work on this
project is on the `v1-d3-scene` branch.
