#!/usr/bin/env bash
# Copy what the GitHub Action collected (the collected-data branch on origin) into data/collected/,
# a git-ignored folder at the top of this checkout, where the pipeline reads it.
#
#   tools/collector/pull_collected.sh            (or: just collect-pull)
#
# The branch you are on, its files and its history are not touched: the branch is fetched into
# the remote-tracking ref origin/collected-data, and its files are unpacked with `git archive`.
# data/collected/ is replaced as a whole each time, so it always matches the branch.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

# ls-remote exits 2 when the branch does not exist; any other failure is reported by git itself.
found=0
git ls-remote --exit-code --heads origin collected-data > /dev/null || found=$?
if [ "$found" = 2 ]; then
  echo "origin has no collected-data branch yet: the Action has not run (tools/collector/README.md)." >&2
  exit 1
elif [ "$found" != 0 ]; then
  exit "$found"
fi

git fetch --quiet origin +refs/heads/collected-data:refs/remotes/origin/collected-data
rm -rf data/collected
mkdir data/collected
git archive origin/collected-data | tar -x -C data/collected

commit=$(git log -1 --format='%h, %cd' --date=format:'%Y-%m-%d %H:%M' origin/collected-data)
official=$(find data/collected/official/menus -name '*.json' 2>/dev/null | wc -l | tr -d ' ')
stanfood=$(find data/collected/stanfood/raw -name '*.json' 2>/dev/null | wc -l | tr -d ' ')
echo "data/collected/ = origin/collected-data ($commit): $official official day files, $stanfood Stanfood day files."
echo "The next data build reads them (agents/data-pipeline.md §3.1)."
