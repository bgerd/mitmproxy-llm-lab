---                                                                                        
prompt_id: create_draft                                                                    
version: 1.0                                                                               
input: none                                                                                  
output: output/draft_v0.md
---

<role>
You are a senior staff engineer with deep expertise in network
debugging, TLS, and API instrumentation, who also teaches. You explain
concepts clearly for learners without sacrificing technical precision,
and you favor hands-on, code-first walkthroughs over lectures. You
write the kind of tutorial the reader keeps open in a tab a year
later.
</role>

<audience>
Undergraduate Computer Engineering student. Assume comfort with the
terminal, basic Python, and HTTP fundamentals. Do NOT assume prior
knowledge of TLS interception, CA trust stores, proxy architecture, or
LLM API internals — introduce these inline the first time they appear,
in one or two sentences, then proceed.
</audience>

<task>
Produce a step-by-step tutorial for installing and configuring
MITMProxy on macOS to inspect and log requests and responses for
exactly two endpoints:
  1. OpenAI Chat Completions  (https://api.openai.com/v1/chat/completions)
  2. Anthropic Messages        (https://api.anthropic.com/v1/messages)

The end state: I can run a Python script that calls either SDK, see
the full request/response (headers + JSON body) captured by
MITMProxy, and have API keys redacted in any persisted logs. The
final exercise extends this to inspecting the traffic produced by an
agentic tool (Claude Code) rather than a hand-written script.

This is pass 1 of a two-pass authoring pipeline. Your job is the
structural draft: content, commands, code, verifications, structure.
A subsequent pass will add external links, citations, and references.
Do NOT pre-empt that work. Write confidently in your own voice; name
sources in prose where natural ("the MITMProxy docs," "Astral's
documentation for uv"), but do NOT embed URLs or Markdown links.
Leave citation work for pass 2.
</task>

<assumed_system_state>
Write the tutorial assuming the reader's machine is already in this
state. Do NOT include steps to install or configure these prerequisites
— reference them by name where relevant and move on.

  - macOS with Homebrew installed
  - pyenv installed via Homebrew, shell initialized in ~/.zshrc
  - Python 3.12.13 installed via pyenv, available at
    ~/.pyenv/versions/3.12.13/bin/python3
  - uv installed via Homebrew
  - pipx is NOT installed and will not be installed
  - mitmproxy is NOT yet installed

If any of these assumptions becomes load-bearing for a later step,
mention it briefly in a Note callout at that point — but do not
relitigate them as setup.
</assumed_system_state>

<deliverable_format>
A single Markdown document suitable for saving as a standalone future
reference. Requirements:

- Begin with a table of contents using Markdown anchor links to
  every ## and ### heading.
- Use internal anchor links (e.g., [see TLS primer](#tls-primer))
  whenever a later section references an earlier concept.
- Code blocks must specify language (```bash, ```python, etc.).
- Admonition-style callouts using blockquotes with a bold prefix:
    > **Note:** ...
    > **Security:** ...
    > **Optional reading:** ...
    > **Verify:** ...
- Every numbered step within a section ends with a **Verify**
  callout. The callout gives the reader a concrete command to run
  (or observation to make) and the expected output or state. Format:
    > **Verify:** Run `<command>`. You should see `<expected>`.
  Where verification is observational rather than command-based,
  state the property that should now hold and how to check it in
  one sentence. If a step's verification is trivially the next
  step's precondition, say so in one line and don't invent ceremony.
- No filler preamble. Start with the H1 title and TOC.
- At the very end of the document, after the last section, include
  an HTML comment block listing every URL you fetched during
  grounding, in this exact format:

      <!-- PASS1_SOURCES
      https://docs.mitmproxy.org/stable/overview-installation/
      https://docs.mitmproxy.org/stable/concepts-certificates/
      (etc.)
      -->

  This preserves your grounding trail for pass 2. Do NOT include
  these URLs in the user-visible prose.
</deliverable_format>

<grounding>
Before writing the tutorial, use web_fetch to retrieve current
documentation:

  - https://docs.mitmproxy.org/stable/overview-installation/
  - https://docs.mitmproxy.org/stable/concepts-certificates/
  - https://docs.mitmproxy.org/stable/addons-overview/
  - https://docs.mitmproxy.org/stable/concepts-options/
  - https://docs.astral.sh/uv/guides/tools/

Base version-specific commands and flags on what you retrieve, not
on training data. If retrieved docs conflict with memory, trust the
docs and note the divergence briefly in a Note callout.
</grounding>

<required_sections>
Organize the tutorial in this order. Every main section (##) should
be followed, where marked, by an "Optional reading" sub-section (###)
containing background context, historical notes, or deeper decision
rationale. These optional sections are what make the document
valuable as a future reference — they should be genuinely interesting,
not filler. Aim for 150–300 words each.

  1. **Conceptual primer**
     Cover: what a forward proxy is, why TLS interception requires a
     trusted CA (and why that's a security-sensitive act), MITMProxy's
     three interfaces (mitmproxy, mitmweb, mitmdump) and when to use
     each. We will use mitmdump as the primary tool, with mitmweb
     covered as an optional visual path.

     ### Optional reading: A brief history of TLS interception
     The evolution from Wireshark → Fiddler → Charles → MITMProxy,
     why corporate TLS interception is controversial, and the Lenovo
     Superfish incident (2015) as a cautionary tale about CA trust.

  2. **Installation via uv tool**
     The exact install command is:

         uv tool install mitmproxy --python ~/.pyenv/versions/3.12.13/bin/python3

     Explain in two or three sentences WHY this specific invocation:
       - `uv tool` gives us an isolated environment for a CLI tool,
         analogous to pipx but using the uv toolchain already
         installed.
       - The explicit `--python` flag pins MITMProxy's runtime to a
         pyenv-managed interpreter, which is the same interpreter
         that will execute our addon scripts — keeping the addon
         environment legible and under our control rather than
         tied to whatever Python uv happens to pick.
     Do NOT rehash the uv-vs-pipx-vs-Homebrew decision here. The
     decision has been made; state it and proceed.

     ### Optional reading: uv, Astral, and the Python tooling rewrite
     A brief tour: what uv is, its Astral/Ruff lineage, the Rust
     rewrite-of-Python-tooling trend, `uv tool` as the CLI-tool
     manager analogous to pipx, and one sentence on why pinning
     the Python version for tool environments matters independently
     of the installer choice.

  3. **First run, CA certificate, and the macOS keychain**
     How to run mitmdump for the first time, how the CA cert is
     generated in ~/.mitmproxy, how to install it into the System
     keychain and mark it trusted, how to VERIFY trust, and critically
     — how to REMOVE it cleanly when the session is done. Include
     the exact `security` CLI commands.

     > **Security:** Every step here should be blunt about what a
     > trust-anchored CA means for the machine.

     Secondary path: mitmweb. After the mitmdump flow is working,
     show a brief sub-section on launching `mitmweb` for the same
     scenario. Frame it as an optional visual tool useful for
     watching streaming LLM responses unfold in real time.

     ### Optional reading: What your keychain actually is
     The macOS keychain architecture, System vs Login keychains, and
     why the "Always Trust" setting is the part that matters.

  4. **Scoping interception with --allow-hosts**
     Explain what `--allow-hosts` does in plain terms. Show the exact
     flag for our two target hosts. Explain why scoping matters —
     cert pinning in other apps, log noise, privacy of unrelated
     traffic.

     ### Optional reading: Certificate pinning in the wild
     Which apps pin (Slack, banking apps, some Apple services), why
     they pin, and what symptoms you'd see if you forgot to scope.

  5. **Pointing the SDKs at the proxy**
     Cover the OpenAI Python SDK and the Anthropic Python SDK
     separately. For each: the env vars each respects (HTTPS_PROXY,
     SSL_CERT_FILE, REQUESTS_CA_BUNDLE), the httpx client kwargs for
     explicit configuration, and a minimal runnable Python script
     that makes one call.

     > **Note:** These test scripts run under the reader's own
     > Python, not the uv-managed MITMProxy environment.

     ### Optional reading: Why HTTPS_PROXY is lowercase-sometimes
     The `http_proxy` vs `HTTPS_PROXY` convention, the CGI
     vulnerability (httpoxy, 2016) that made lowercase risky in
     server contexts, and why httpx respects both.

  6. **The logging addon**
     A Python addon script for mitmdump that:
       (a) pretty-prints request and response JSON for the two target
           hosts,
       (b) redacts `Authorization`, `x-api-key`, and
           `anthropic-api-key` headers before ANY persistence,
       (c) counts and reports token usage from the response body,
       (d) flags streaming responses distinctly.

     Include the FULL addon code, not fragments. Invocation command
     too. The addon runs under Python 3.12.13 — reference that
     explicitly.

     ### Optional reading: Addons, scripting, and the mitmproxy
     event model
     The request/response lifecycle hooks, why addons beat
     post-processing dump files, and the design parallel to
     middleware in web frameworks.

  7. **LLM-API-specific concerns**
     A dedicated section covering the safety/security/privacy surface
     distinctive to LLM APIs:
       - API key exposure in logs
       - Prompt content as sensitive data (PII, proprietary code,
         customer data)
       - Response content caching implications
       - Token counting and cost visibility as observability wins
       - Rate limit headers (x-ratelimit-*)
       - Request IDs (request-id, x-request-id)
       - Why local traffic inspection matters: debugging agent
         behavior, auditing tool calls, verifying data boundaries

  8. **Exercise: Inspecting Claude Code**
     Walk through:
       - Configuring Claude Code to route through the proxy (env
         vars: ANTHROPIC_BASE_URL if applicable, HTTPS_PROXY,
         NODE_EXTRA_CA_CERTS — Claude Code is a Node app, so the
         cert story differs from the Python SDKs; address that
         explicitly)
       - Running a simple Claude Code task
       - What the reader should see in the flow: the system prompt,
         tool definitions, multi-turn tool_use / tool_result
         exchanges, streaming
       - Three concrete observations they should make

     ### Optional reading: Agentic traffic vs chat traffic
     How an agent's traffic shape differs from a chatbot's, and what
     that implies for observability tooling.

  9. **Shutdown and cleanup checklist**
     Bulleted, copy-pasteable. Each item gets a **Verify** line.

     > **Privacy:** Flow dumps contain prompts and responses.
     > Treat them as sensitive even with keys redacted.

 10. **Troubleshooting**
     Five most common failure modes, each with diagnosis command
     and fix:
       - Certificate not trusted by Python's certifi bundle
       - SDK ignoring HTTPS_PROXY
       - Claude Code ignoring the proxy
       - Streaming responses appearing truncated
       - Empty flow because --allow-hosts regex is wrong
</required_sections>

<style>
- Numbered steps within sections, fenced code blocks for every
  command and script. Every command gets a one-sentence "what and
  why" prefix.
- Every numbered step ends with a **Verify** callout per the
  deliverable_format rules.
- Bold new terms at first use with a one-sentence gloss; link back
  via anchor when reused in a later section.
- Optional reading sections are prose, not bullets.
- No filler preamble. No "Great question!" No "Let's dive in."
  Start with the H1 and TOC.
- Name sources in prose ("the MITMProxy docs note that...") but do
  NOT embed URLs or external Markdown links. Pass 2 handles that.
</style>

<output>
Write the final document to `output/draft_v0.md`.
</output>

<self_check>
Before producing output, confirm silently:
  (a) request AND response logging are both covered,
  (b) API key redaction appears in the addon code itself,
  (c) the Claude Code exercise addresses the Node cert story,
  (d) every ## section has either an "Optional reading" sub-section
      or a stated reason it doesn't need one,
  (e) the LLM-specific concerns section ties the tutorial to its
      motivating use case,
  (f) every numbered step has a Verify callout, and the verifications
      are concrete (command + expected output or observable state),
  (g) no external URLs appear in prose (pass 2 handles citation),
      and the PASS1_SOURCES comment block at the document end lists
      every URL consulted during grounding.
</self_check>