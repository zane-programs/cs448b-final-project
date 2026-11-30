# How this run's model calls were made

Model: Claude Haiku 5.5 (`claude-haiku-5-5`), one call per batch, on 2026-11-30.

As for the runs of 2026-11-10 (see `dish_review.v1.run1/HOW_RUN.md`): there is no API key on the
build machine, so each call was a Claude Code subagent running on Haiku, not a bare API request.
Each batch was a separate subagent with no memory of any other. Each was told, with NNN the batch
number and the paths written out in full:

> Read exactly two files with the Read tool, and no others:
> 1. `data/annotations/diet/prompts/term_facts.v1.md` : your instructions.
> 2. `data/annotations/diet/runs/term_facts.v1.run1/batch_NNN.in.jsonl` : the input lines, one item per line.
>
> Follow the instructions in the first file exactly, for every input line of the second file,
> working from your own knowledge of food.
>
> Write your answer with the Write tool to `…/batch_NNN.out.jsonl`. The file must contain exactly
> what the instructions ask for and nothing else: one JSON object per input line, in the input
> order, no code fences, no commentary, no blank lines. Copy each key (the term or the dish_key)
> character for character from the input, including odd spellings, capitals, quotation marks and
> punctuation; never correct it.
>
> Do not read, list or search any other file or folder, do not run commands, and do not use the
> web. Your final message is only the number of lines you wrote.

Differences from the procedure in `tools/pipeline/README.md` (a single message holding the prompt
text, an empty line and the batch): the model also saw Claude Code's own system prompt and this
repository's `CLAUDE.md`, and it wrote its reply to the file itself. `batch_NNN.out.jsonl` is that
file, unedited.

This run labelled every ingredient term in use: its normalized name, and whether it is alcohol, an
allium or root vegetable, contains gluten, and which allergens it carries.

## Refused batches

The ingest refuses a whole batch on any fault and the batch is asked again, as a new subagent with
the same instructions. First replies refused on 2026-11-30:

- `batch_005` and `batch_039`: the file ended with a stray `</content>` line after the 40 answers.

The refused replies are not kept in this folder; the accepted second replies are.

## After this run

The rows this run added were then read by a reviewer model (Claude Sonnet 5.5) and checked by a
second (Claude Opus 5.5). Their corrections are in `data/annotations/diet/reviews/`, whose README
says what each found; a corrected row's `method` in the table names the model that decided it.
