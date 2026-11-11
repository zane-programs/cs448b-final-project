#!/usr/bin/env bash
# Builds a Spark LoD file (.rad) from a splat file, with Spark's own build-lod tool.
#
#   tools/scripts/build-rad.sh <input.ply|.spz> [build-lod flags]
#
# Writes <input>-lod.rad next to the input. Runs `build-lod --quality`, adding --max-sh=2 unless
# you pass a --max-sh flag yourself; any other flags (for example --cluster-sh) pass straight
# through. See agents/web-app-spec.md §10 and §14.1.
#
# Needs Rust (https://rustup.rs) and a Spark checkout at the tag below: the folder named by
# SPARK_SRC, or else one this script clones on first use. The first run also compiles build-lod,
# which takes a minute or two.
set -euo pipefail

SPARK_TAG="v2.4.0" # must match the @sparkjsdev/spark version in package.json
SPARK_SRC="${SPARK_SRC:-$HOME/.cache/cs448b-final-project/spark-$SPARK_TAG}"

if [ $# -lt 1 ]; then
  echo "usage: tools/scripts/build-rad.sh <input.ply|.spz> [build-lod flags]" >&2
  exit 2
fi
input="$1"
shift
if [ ! -f "$input" ]; then
  echo "no such file: $input" >&2
  exit 1
fi
if ! command -v cargo >/dev/null; then
  echo "cargo not found: install Rust from https://rustup.rs" >&2
  exit 1
fi
if [ ! -d "$SPARK_SRC" ]; then
  git clone --depth 1 --branch "$SPARK_TAG" https://github.com/sparkjsdev/spark.git "$SPARK_SRC"
fi

flags=("$@")
case " $* " in
  *" --max-sh"*) ;;
  *) flags+=(--max-sh=2) ;;
esac

cargo run --quiet --release --manifest-path "$SPARK_SRC/rust/build-lod/Cargo.toml" -- \
  --quality "${flags[@]}" "$input"
