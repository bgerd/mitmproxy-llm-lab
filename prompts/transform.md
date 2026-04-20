---
prompt_id: transform
version: 1.0.0
input: input/<filename>
output: output/<filename_stem>_transformed.md
---

# Task: Transform to Structured Markdown

Convert the input file into clean, well-structured markdown. Apply the
following rules without altering the underlying content.

## Rules

1. Add a top-level `# Title` derived from the content if one is not present
2. Break continuous prose into logical sections with `##` headings
3. Convert any implicit lists into proper markdown bullet or numbered lists
4. Preserve all data, names, dates, and figures exactly as written
5. Do not add commentary, summaries, or new content

## Instructions

1. Read the input file specified in the invocation
2. Apply the transformation rules above
3. Write the result to `output/<input_stem>_transformed.md`
4. Confirm the output path when done
