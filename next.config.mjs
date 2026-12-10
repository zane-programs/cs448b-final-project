import { fileURLToPath } from 'node:url'
import createMDX from '@next/mdx'

// Plugins are named by package or by absolute file path, never passed as functions: Turbopack
// (the bundler) can only hand strings to the MDX compiler.
const local = (file) => fileURLToPath(new URL(`./mdx/${file}`, import.meta.url))

const withMDX = createMDX({
  options: {
    // What each plugin adds to MDX is described in docs/AUTHORING.md.
    remarkPlugins: [
      'remark-frontmatter',
      'remark-gfm',
      'remark-math',
      'remark-smartypants',
      local('remark-mdx-typescript.mjs'),
      local('remark-images.mjs'),
      local('remark-cell-source.mjs'),
    ],
    rehypePlugins: ['rehype-katex', local('rehype-code.mjs'), 'rehype-slug', local('rehype-link-defaults.mjs')],
  },
})

/** @type {import('next').NextConfig} */
const nextConfig = {
  // Build plain files into out/. There is no server.
  output: 'export',
  // /example/ is written as example/index.html, which every static host serves the same way.
  trailingSlash: true,
  images: { unoptimized: true },
  pageExtensions: ['ts', 'tsx', 'mdx'],
  // Next.js would otherwise write its own block into AGENTS.md. CLAUDE.md carries that advice.
  agentRules: false,
  turbopack: {
    // This folder is the project. Without this, Next.js guesses from lockfiles it finds higher up.
    root: import.meta.dirname,
    rules: {
      // `import rows from './table.csv'`
      '*.csv': { loaders: [local('csv-loader.mjs')], as: '*.js' },
    },
  },
}

export default withMDX(nextConfig)
