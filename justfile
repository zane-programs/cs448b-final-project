# Shortcuts for working on the article. Run `just` to list them.
# Each recipe is one or two plain commands; nothing here is needed to use pnpm directly.

# Heavy jobs run at background priority on macOS, so the laptop stays usable meanwhile.
quiet := if os() == "macos" { "taskpolicy -b" } else { "" }

default:
    @just --list --unsorted

# Install dependencies
install:
    pnpm install

# Start the dev server: http://localhost:3000 (the article) and /example/ (the demo)
dev:
    pnpm exec next dev

# Build the static site into out/
build:
    {{quiet}} pnpm exec next build

# Build, then serve out/ at http://localhost:4173 the way a static host would
preview: build
    python3 -m http.server 4173 --directory out

# Everything that must pass before a deploy: lint, types, editor tests, build
check: lint types test build

# Lint and check formatting (Biome)
lint:
    pnpm exec biome check .

# Fix formatting and the lint problems that have a safe fix
format:
    pnpm exec biome check --write .

# Type-check the TypeScript files, then the MDX articles
types:
    pnpm exec next typegen
    pnpm exec tsc --noEmit
    node mdx/editor/check.mjs

# Test the MDX editor support: completion, type errors and syntax colouring in .mdx
test:
    node --test tests/*.test.mjs

# Test MDX support inside a real VS Code. Opens a separate window with an empty profile.
test-editor:
    node tools/test-mdx-editor.mjs

# Browser tests against the built site: every cell draws, no accessibility violations
e2e: build
    pnpm exec playwright test

# Delete build output and caches. Do this after editing a plugin in mdx/.
clean:
    rm -rf .next out

# Build and publish to Cloudflare (https://dining.shagworm.com)
deploy: build
    pnpm exec wrangler deploy

# Install this repo's VS Code extension for MDX. Changes your editor; run it yourself, once.
install-mdx-editor:
    node tools/install-mdx-editor.mjs
