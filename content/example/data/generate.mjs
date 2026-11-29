// Writes the synthetic data used by the example article. Nothing here is real.
//
//     node content/example/data/generate.mjs
//
// The random numbers come from a fixed seed, so running it again writes the same files.

import { writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

/** mulberry32: a small seeded random number generator. Returns numbers in [0, 1). */
function random(seed) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

const here = (file) => fileURLToPath(new URL(file, import.meta.url))
const labels = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']

// demo-items.csv: eight items with two unrelated measures.
{
  const next = random(1)
  const rows = labels.map((label) => [label, 10 + Math.round(next() * 80), 5 + Math.round(next() * 40)])
  writeFileSync(here('./demo-items.csv'), ['label,value,share', ...rows.map((row) => row.join(','))].join('\n') + '\n')
}

// demo-series.json: one value per item per year, as a random walk.
{
  const next = random(2)
  const rows = []
  for (const label of labels) {
    let value = 20 + next() * 30
    for (let year = 2000; year <= 2025; year++) {
      value = Math.max(2, value + (next() - 0.45) * 8)
      rows.push({ label, year, value: Math.round(value * 10) / 10 })
    }
  }
  writeFileSync(here('./demo-series.json'), JSON.stringify(rows) + '\n')
}

// public/example/demo-points.csv: 4,000 points in four blobs, fetched in the browser.
{
  const next = random(3)
  // Box-Muller: turns two uniform random numbers into one normally distributed number.
  const normal = () => Math.sqrt(-2 * Math.log(1 - next())) * Math.cos(2 * Math.PI * next())
  const blobs = [
    { cluster: 'a', x: 30, y: 60, spread: 9 },
    { cluster: 'b', x: 62, y: 35, spread: 12 },
    { cluster: 'c', x: 75, y: 78, spread: 6 },
    { cluster: 'd', x: 45, y: 20, spread: 5 },
  ]
  const rows = []
  for (let i = 0; i < 4000; i++) {
    const blob = blobs[Math.floor(next() * blobs.length)]
    const x = blob.x + normal() * blob.spread
    const y = blob.y + normal() * blob.spread
    rows.push(`${x.toFixed(2)},${y.toFixed(2)},${blob.cluster}`)
  }
  writeFileSync(here('../../../public/example/demo-points.csv'), ['x,y,cluster', ...rows].join('\n') + '\n')
}
