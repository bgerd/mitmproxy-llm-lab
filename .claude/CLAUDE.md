# Project Context

This project produces a technical tutorial on using MITMProxy to inspect LLM API traffic (OpenAI and Anthropic). It uses a multi-pass drafting pipeline driven by reusable prompt templates.

## Pipeline

```
create_draft  →  enrich_draft  →  [annotate input]  →  refine_draft
```

1. `create_draft` — generates the initial tutorial from scratch
2. `enrich_draft` — deepens technical content (grounding, code examples, callouts)
3. `refine_draft` — applies reader feedback annotations and proposes further improvements

After `refine_draft`, the output must pass `scripts/verify_refinement.py` before being considered complete.

## Conventions

- **Prompts** live in `prompts/` — self-contained markdown files with YAML front matter
- **Inputs** live in `input/` — read-only; never modify these files
- **Outputs** go to `output/` — use the input stem with a descriptive suffix (e.g. `draft_v1_refined.md`)
- **Scripts** live in `scripts/` — do not modify verification scripts

## Execution pattern

When asked to run a prompt against an input:
1. Read the prompt file for task instructions
2. Read the specified input file for content
3. Follow the prompt's output specification exactly, including any verification steps
4. Write results to `output/` unless instructed otherwise

## refine_draft verification

After writing a refined output, always run:

```bash
python3 scripts/verify_refinement.py input/<file>.md output/<file>_refined.md
```

Do not proceed until the script prints `PASS`. Do not edit the verification script to force a pass.

## Constraints

- Do not modify any file under `input/`
- Do not modify any file under `prompts/` unless explicitly asked to edit the prompt itself
- Do not modify `scripts/verify_refinement.py`
- Prefer creating new output files over overwriting existing ones
