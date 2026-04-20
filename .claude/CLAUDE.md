# Project Context

This project processes input files using reusable prompt templates.

## Conventions

- **Prompts** live in `prompts/` — each is a self-contained markdown file describing a task
- **Inputs** live in `input/` — treat all files here as read-only; never modify them
- **Outputs** go to `output/` — mirror the input filename with a descriptive suffix (e.g. `report_summary.md`)

## Execution pattern

When asked to run a prompt against an input:
1. Read the prompt file for task instructions
2. Read the specified input file for content
3. Follow the prompt's output specification exactly
4. Write results to `output/` unless instructed otherwise

## Constraints

- Do not modify any file under `input/`
- Do not modify any file under `prompts/` unless explicitly asked to edit the prompt itself
- Prefer creating new output files over overwriting existing ones
