# How this run's model calls were made

Model: Claude Haiku 5.5 (`claude-haiku-5-5`), one call per batch, on 2026-11-10.

There is no API key on the build machine, so each call was a Claude Code subagent running on Haiku
rather than a bare API request. Each subagent was told only: "Read the file `batch_NNN.task.md` with
the Read tool and do exactly what it says." A task file (not committed: it holds absolute
local paths) read, with NNN the batch number:

> Read exactly two files with the Read tool, and no others:
> 1. `annotations/diet/prompts/dish_review.v1.md` — your instructions.
> 2. `annotations/diet/runs/dish_review.v1.run1/batch_NNN.in.jsonl` — the input lines, one dish per line.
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
an empty line and the batch): the model also saw Claude Code's own system prompt and the task file,
and it wrote its reply to the file itself. Each batch was a separate subagent with no memory of any
other. `batch_NNN.out.jsonl` is that file, unedited.

## Refused batches

The ingest refuses a whole batch on any fault and the batch is asked again, as a new subagent with
the same task file. First replies refused on 2026-11-10:

- `batch_045`: one dish unanswered ("asian beef rice bowl").
- `batch_049`: a key was not copied exactly ("chimichurri steak *not halal*" came back in capitals).
- `batch_053`: one dish unanswered ("jackfruit grits").
- `batch_063`: a key was "corrected" ("verdura de la milpia" came back as "verdura de la milpa").

The refused replies are not kept in this folder; the accepted second replies are.
