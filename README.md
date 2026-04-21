# mitmproxy-llm-lab

A tutorial project that teaches how to use [MITMProxy](https://mitmproxy.org/) to inspect and log LLM API traffic on macOS, covering the OpenAI Chat Completions and Anthropic Messages endpoints.

The tutorial is produced through a three-pass Claude Code pipeline: **create → enrich → refine**.

---

## Requirements

- [Claude Code](https://docs.anthropic.com/en/docs/claude-code) installed and authenticated
- Python 3 (for `scripts/verify_refinement.py`)

---

## Project structure

```
mitmproxy-llm-lab/
├── .claude/
│   └── CLAUDE.md              # Auto-loaded project context and conventions
├── prompts/
│   ├── create_draft.md        # Pass 1: generate the tutorial from scratch
│   ├── enrich_draft.md        # Pass 2: deepen technical content and grounding
│   └── refine_draft.md        # Pass 3: apply reader feedback annotations
├── scripts/
│   └── verify_refinement.py   # Verifies that refinement preserves protected content
├── input/                     # Source drafts and annotated files (read-only)
├── output/                    # Generated outputs (gitignored by default)
├── .gitignore
└── README.md
```

---

## Pipeline

### Pass 1 — Create

Run this prompt to generate the initial tutorial:

```
Read prompts/create_draft.md and produce the initial tutorial
```

Output: `output/draft_v0.md`

---

### Pass 2 — Enrich

Run this prompt to deepen the technical content:

```
Read prompts/enrich_draft.md and apply it to output/draft_v0.md
```

Output: `output/draft_v0_enriched.md`

To continue to Pass 3, copy the enriched output to `input/draft_v1.md`.

---

### Pass 3 — Refine

The refine pass applies structured feedback annotations you add to the input draft. Before running it, annotate the file with `<!-- FEEDBACK ... -->` blocks.

#### Annotation syntax

There are three action types:

**`revise`** — replace existing content with a new version:
```html
<!-- FEEDBACK id="1" action="revise" -->
[original paragraph or sentence to replace]
<!-- NOTE: what change is needed and why -->
<!-- /FEEDBACK -->
```

**`insert-after`** — add new content after this location:
```html
<!-- FEEDBACK id="2" action="insert-after" -->
<!-- NOTE: what to insert and its scope (e.g. "add a callout warning about X") -->
<!-- /FEEDBACK -->
```

**`remove`** — delete the wrapped content entirely:
```html
<!-- FEEDBACK id="3" action="remove" -->
[original content to delete]
<!-- NOTE: why this should be removed -->
<!-- /FEEDBACK -->
```

#### Annotation rules

- Assign each block a unique sequential integer `id`.
- Wrap only the specific content the feedback concerns — keep blocks small and localized.
- Do not add an `origin` attribute. That attribute is reserved for model-proposed blocks; only blocks with `origin="proposed"` are passed through without being applied.
- Do not annotate content inside an existing `<!-- FEEDBACK origin="proposed" ... -->` block. To promote a proposed block to a user block, remove its `origin="proposed"` attribute instead.

#### Running the pass

Save the annotated file to `input/` (e.g. `input/draft_v1.md`), then run:

```
Read prompts/refine_draft.md and apply it to input/draft_v1.md
```

Output: `output/draft_v1_refined.md`

The prompt automatically runs the verification script after writing the output:

```bash
python3 scripts/verify_refinement.py input/draft_v1.md output/draft_v1_refined.md
```

A `PASS` result confirms that all content outside feedback zones was preserved verbatim.

---

### Reading the REFINEMENT_LOG

The output file contains a `<!-- REFINEMENT_LOG ... -->` block just before the `PASS1_SOURCES` block at the end. It has six sections:

| Section | What it contains |
|---|---|
| **Applied** | Every user FEEDBACK block that was executed — id, action, one-line summary |
| **Deviations** | Cases where the model applied the spirit rather than the letter of a NOTE, with rationale |
| **Ungrounded** | NOTEs that required technical verification that could not be completed; original content was left in place |
| **Passed through** | Proposed FEEDBACK blocks carried forward unchanged from the input |
| **Newly proposed** | New model-proposed FEEDBACK blocks added this run — a scannable index of what to review |
| **Unlocalized observations** | Issues noticed that were too vague or sweeping to express as a localized proposal |

**Start by reading Deviations and Ungrounded.** These flag cases where your feedback was not fully honoured and may need follow-up annotation in the next pass.

---

### Handling model-proposed FEEDBACK blocks

The model may insert proposal blocks on its own initiative:

```html
<!-- FEEDBACK id="proposed-N" action="revise|insert-after|remove" origin="proposed" -->
<!-- TARGET: which paragraph or code block the proposal concerns -->
<!-- NOTE: what change is suggested and why -->
<!-- /FEEDBACK -->
```

These are **not applied automatically**. For each one, choose an action:

| Action | What to do |
|---|---|
| **Accept** | Remove the `origin="proposed"` attribute and add content to wrap (for `revise`/`remove`), or leave as-is (for `insert-after`). The block becomes a user FEEDBACK block and will be applied on the next pass. |
| **Reject** | Delete the block entirely. |
| **Defer** | Leave it unchanged. It will be passed through again on the next run without generating a duplicate proposal. |

---

### Iterating

To run another refinement pass on the same document:

1. Copy `output/draft_v1_refined.md` to `input/draft_v2.md`.
2. Annotate `input/draft_v2.md` with new FEEDBACK blocks, and promote or reject any proposed blocks.
3. Run: `Read prompts/refine_draft.md and apply it to input/draft_v2.md`
4. Output: `output/draft_v2_refined.md`

---

## Non-interactive usage

```bash
claude -p "Read prompts/refine_draft.md and apply it to input/draft_v1.md"
```

---

## Conventions

| Directory  | Purpose                                    | Mutable?            |
|------------|--------------------------------------------|---------------------|
| `.claude/` | Project context loaded on every session    | Edit intentionally  |
| `prompts/` | Reusable task templates                    | Edit to evolve      |
| `input/`   | Source drafts (read-only by convention)    | **Never**           |
| `output/`  | Generated results (gitignored by default)  | Claude writes here  |
| `scripts/` | Verification tooling                       | **Never**           |
