# Notes from the data hunt

These notes were written in the laptop folder `~/stanford-dining-data-exploration/research/`
between 2026-11-01 and 2026-11-29, mostly by AI agents working for Zane, while the data was
being found and the first pipeline was built. They are copied here unedited as background to
`tools/pipeline/` and `tools/collector/`. Paths in them refer to that folder and to the first
pipeline (`pipeline/build_unified.py`), which this repository's pipeline replaced; where the two
disagree, `tools/pipeline/README.md` and `agents/data-pipeline.md` describe what is built now.

| note | about |
|---|---|
| `01-web-archives.md` | what web archives hold of the official menu site (no dishes) |
| `02-code-and-datasets.md` | other people's scrapers and datasets that were found |
| `05-official-site.md` | how the official menu site works, and its traps for a collector |
| `06-mirror-and-unified.md` | the mirrors and the first unified table |
| `07-stanfood.md` | Stanfood's history |
| `08-hours-history.md` | published dining-hall hours over time |
| `09-diet-classifier.md` | the first pipeline's diet classifier (replaced; see `agents/data-pipeline.md` §6) |
| `10-explainer-angles.md` | results of the agent-driven experiments of 2026-11-29, as computed on the first pipeline's table |

Notes 03 and 04 of that folder (institutional contacts, people to write to, and unsent draft
messages) were not copied: they hold other people's contact details.

**About note 10.** It was written by an agent, from experiments agents ran, and it recommends
story angles and charts. Those are the agent's suggestions, not decisions: Zane designs the
article. Its numbers come from the first pipeline's table. The experiments have since been
ported to this repository's tables (`tools/experiments/`), and each folder's README there lists
the figures that changed. `tools/experiments/README.md` also lists the statements in note 10 that
the scripts themselves do not support; read that list before quoting the note.
