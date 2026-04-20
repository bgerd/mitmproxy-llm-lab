# claude-code-starter

A minimal starter project for running reusable prompt templates against input
files using [Claude Code](https://docs.anthropic.com/en/docs/claude-code).

---

## Project structure

```
claude-code-starter/
├── .claude/
│   └── CLAUDE.md          # Auto-loaded project context and conventions
├── prompts/
│   ├── summarize.md        # Produce a structured summary of an input file
│   └── transform.md        # Convert an input file to clean markdown
├── input/
│   └── sample_report.txt   # Example input (read-only by convention)
├── output/                 # Generated files land here (gitignored)
├── .gitignore
└── README.md
```

---

## Quickstart

**1. Open the project in Claude Code**

```bash
cd claude-code-starter
claude
```

**2. Run a prompt against an input file**

In the Claude Code interactive shell:

```
Read prompts/summarize.md and apply it to input/sample_report.txt
```

```
Read prompts/transform.md and apply it to input/sample_report.txt
```

**3. Check your output**

```bash
ls output/
cat output/sample_report_summary.md
```

---

## Non-interactive (scripted) usage

```bash
claude -p "Read prompts/summarize.md and apply it to input/sample_report.txt"
```

---

## Adding your own prompts

1. Create a new file under `prompts/` using the existing files as a template
2. Include YAML front matter with `prompt_id`, `version`, `input`, and `output` fields
3. Write clear task instructions and an explicit output format section
4. Invoke it from the Claude Code shell the same way as above

## Adding input files

Drop any text-based file into `input/`. Claude Code will treat everything in
that directory as read-only source material per the conventions in
`.claude/CLAUDE.md`.

---

## Conventions

| Directory | Purpose | Mutable? |
|-----------|---------|----------|
| `.claude/` | Project context loaded on every session | Edit intentionally |
| `prompts/` | Reusable task templates | Edit to evolve prompts |
| `input/` | Source material | **Read-only** |
| `output/` | Generated results (gitignored) | Claude writes here |

---

## Requirements

- [Claude Code](https://docs.anthropic.com/en/docs/claude-code) installed and authenticated
