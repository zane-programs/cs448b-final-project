# How this run's model calls were made

Model: Claude Haiku 5.5 (`claude-haiku-5-5`), one call per batch, on 2026-11-10.

There is no API key on the build machine, so each call was a Claude Code subagent running on Haiku
rather than a bare API request. The subagent was given this wrapper, with NNN the batch number,
and nothing else:

> Read exactly two files with the Read tool, and no others:
> 1. `annotations/diet/prompts/ingredient.v1.md` — your instructions.
> 2. `annotations/diet/runs/ingredient.v1.run2/batch_NNN.in.jsonl` — the input lines.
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

This is the repeat run: a second, independent answer for a fixed random 10% of run 1's terms (186 terms, 4 batches).
`batch_002` was asked twice, and both replies trip the same ingest rule: "served with fried egg" is marked not an ingredient yet given the category egg. The second reply is kept here as it came. The repeat run adds nothing to the table in any case; `diet_checks.py` reads these files directly for the run-to-run agreement. Whether a note may carry a category is an open question for the owner (2026-11-10).
