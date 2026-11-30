# How this run's model calls were made

Model: Claude Haiku 5.5 (`claude-haiku-5-5`), one call per batch, on 2026-11-10.

There is no API key on the build machine, so each call was a Claude Code subagent running on Haiku
rather than a bare API request. The subagent was given this wrapper, with NNN the batch number,
and nothing else:

> Read exactly two files with the Read tool, and no others:
> 1. `annotations/diet/prompts/ingredient.v1.md` — your instructions.
> 2. `annotations/diet/runs/ingredient.v1.run1/batch_NNN.in.jsonl` — the input lines.
>
> Follow the instructions in the first file exactly, for every input line of the second file,
> working from your own knowledge of food.
>
> Write your answer with the Write tool to `…/batch_NNN.out.jsonl`. The file must contain exactly
> what the instructions ask for and nothing else: one JSON object per input line, in the input
> order, no code fences, no commentary, no blank lines.
>
> Do not read, list or search any other file or folder, do not run commands, and do not use the
> web. Your final message is only the number of lines you wrote.

Differences from the procedure in `pipeline/README.md` (a single message holding the prompt text,
an empty line and the batch): the model also saw Claude Code's own system prompt and this wrapper,
and it wrote its reply to the file itself. Each batch was a separate subagent with no memory of any
other. `batch_NNN.out.jsonl` is that file, unedited.

## Refused batches

The ingest refuses a whole batch on any fault and the batch is asked again, as a new subagent with
the same wrapper. First replies refused on 2026-11-10:

- `batch_019`: "served with fried egg" was marked not an ingredient yet given a category.
- `batch_026`: "contains red dye" was marked not an ingredient yet given a category.
- `batch_029`: "beef shawarma wrap" had `sauce` in `may_contain`, which is not a category.

The refused replies are not kept in this folder; the accepted second replies are.
