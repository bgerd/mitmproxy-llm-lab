# Intercepting LLM API Traffic with MITMProxy on macOS

## Table of contents

- [1. Conceptual primer](#1-conceptual-primer)
  - [Optional reading: a brief history of TLS interception](#optional-reading-a-brief-history-of-tls-interception)
- [2. Installation via uv tool](#2-installation-via-uv-tool)
  - [Optional reading: uv, Astral, and the Python tooling rewrite](#optional-reading-uv-astral-and-the-python-tooling-rewrite)
- [3. First run, the CA certificate, and the macOS keychain](#3-first-run-the-ca-certificate-and-the-macos-keychain)
  - [3a. The mitmweb alternative](#3a-the-mitmweb-alternative)
  - [Optional reading: what your keychain actually is](#optional-reading-what-your-keychain-actually-is)
- [4. Scoping interception with --allow-hosts](#4-scoping-interception-with---allow-hosts)
  - [Optional reading: certificate pinning in the wild](#optional-reading-certificate-pinning-in-the-wild)
- [5. Pointing the SDKs at the proxy](#5-pointing-the-sdks-at-the-proxy)
  - [Optional reading: why HTTPS_PROXY is lowercase-sometimes](#optional-reading-why-https_proxy-is-lowercase-sometimes)
- [6. The logging addon](#6-the-logging-addon)
  - [Optional reading: addons, scripting, and the mitmproxy event model](#optional-reading-addons-scripting-and-the-mitmproxy-event-model)
- [7. LLM-API-specific concerns](#7-llm-api-specific-concerns)
  - [Performance overhead of mitmproxy for LLM API calls](#performance-overhead-of-mitmproxy-for-llm-api-calls)
- [8. Exercise: inspecting Claude Code](#8-exercise-inspecting-claude-code)
  - [Optional reading: agentic traffic vs chat traffic](#optional-reading-agentic-traffic-vs-chat-traffic)
- [9. Shutdown and cleanup checklist](#9-shutdown-and-cleanup-checklist)
- [10. Troubleshooting](#10-troubleshooting)

---

## 1. Conceptual primer

A **forward proxy** is a network intermediary that your client talks to instead of talking to the destination server directly. The client sends its request to the proxy, and the proxy forwards that request onward on the client's behalf. This is the opposite of a **reverse proxy** (think nginx in front of a web app), which sits in front of servers and handles incoming traffic on their behalf. MITMProxy is a forward proxy: your Python process or Claude Code instance is the client, MITMProxy is the middle, and `api.openai.com` or `api.anthropic.com` is the destination.

**TLS interception** is the trick that lets MITMProxy see inside HTTPS traffic. When your client tries to open an HTTPS connection to `api.openai.com`, MITMProxy intercepts the handshake, impersonates the destination by generating a certificate for `api.openai.com` on the fly, and signs that certificate with its own **Certificate Authority** (the **mitmproxy CA**). For the impersonation to succeed, your client has to trust the mitmproxy CA. That trust is granted by installing the mitmproxy CA certificate into your machine's trust store.

> **Security:** Trusting a CA is a security-critical act. Any entity in possession of that CA's private key can mint a valid-looking certificate for *any* domain on the internet and transparently decrypt your HTTPS traffic to it. The mitmproxy CA's private key lives at `~/.mitmproxy/mitmproxy-ca.pem`. For the duration of any MITMProxy session, treat that file and your machine as if they form a single sensitive boundary. Untrust and remove the CA the moment you are done. [See the cleanup checklist.](#9-shutdown-and-cleanup-checklist)

MITMProxy ships three frontends to the same underlying engine:

1. **mitmproxy** is an interactive terminal UI (curses-based). Good when you want to browse flows interactively in a single terminal window and don't need a mouse.
2. **mitmweb** is a browser-based UI served on `localhost`. Good when you want to click through a long list of flows, or when you want to watch a streaming response unfold visually.
3. **mitmdump** is a non-interactive, command-line tool that prints flows as they happen and runs Python addons. It is the `tcpdump` of the mitmproxy family: scriptable, quiet, and pipeable. This tutorial uses **mitmdump** as the primary tool and covers **mitmweb** as an optional visual path in [section 3a](#3a-the-mitmweb-alternative).

### Optional reading: a brief history of TLS interception

Network debugging has been a recurring problem for as long as the web has existed, and the tools reflect the era they were built in. **Wireshark** (1998, originally Ethereal) captures packets at the network interface level. It can decode unencrypted HTTP, but once TLS entered mainstream use in the 2000s, Wireshark could only observe that something encrypted was happening, not what. **Fiddler**, launched inside Microsoft in 2003 and later spun out, was the first widely used proxy-based HTTPS interception tool: instead of passively sniffing, it actively terminated TLS with its own CA. **Charles**, a commercial shareware tool popular on macOS from the mid-2000s, offered the same model with a polished UI. **MITMProxy** arrived in 2010, written by Aldo Cortesi in Python, and distinguished itself by being open source, scriptable, and cross-platform.

Corporate TLS interception has always been controversial. Many enterprises run their own intercepting proxies on employee machines so they can scan outbound traffic for data exfiltration or malware; the tradeoff is that those same proxies can (in principle) also observe banking logins, medical portal activity, and personal email. The 2015 **Lenovo Superfish** incident crystallized the risk: Lenovo shipped consumer laptops preinstalled with Superfish Visual Discovery, an adware product that used a self-signed CA (from Komodia) to inject ads into HTTPS pages. The CA's private key was the same on every laptop and was recoverable from the Superfish binary. Any attacker with that key could forge valid-looking certificates for any site on the internet for any Superfish user. The episode set a lasting precedent: treat locally installed CAs as active security surface, not passive configuration.

---

## 2. Installation via uv tool

1. **Install mitmproxy as a uv-managed tool, pinned to your pyenv Python.** The `uv tool` command installs a CLI application into its own isolated environment with its own interpreter, the same role pipx plays, but using the uv toolchain you already have on the machine. The explicit `--python` flag pins MITMProxy's runtime to the pyenv-managed interpreter, which is the same interpreter that will execute our addon scripts in [section 6](#6-the-logging-addon). Keeping the addon environment legible and under our control is worth the one flag.

   > **Prerequisites:** This tutorial assumes the following machine state:
   > - **macOS** with **Homebrew** installed
   > - **pyenv** installed via Homebrew, with shell initialization added to `~/.zshrc`
   > - **Python 3.12.13** installed via pyenv, available at `~/.pyenv/versions/3.12.13/bin/python3`
   > - **uv** installed via Homebrew
   > - **Claude Code** installed
   > - **mitmproxy** is *not* yet installed
   >
   > uv installs tool executables into `~/.local/bin`. If this directory is not already on your `PATH`, the installed commands (`mitmdump`, `mitmproxy`, `mitmweb`) won't be found. Run `uv tool update-shell` once to have uv add `~/.local/bin` to your shell profile, then open a new terminal (or `source` your profile) so the change takes effect. This is a one-time setup step; subsequent `uv tool install` commands will work without repeating it.

   ```bash
   uv tool install mitmproxy --python ~/.pyenv/versions/3.12.13/bin/python3
   ```

   > **Verify:** Run `mitmdump --version`. You should see a mitmproxy version line, an `OpenSSL` line, and a `Python 3.12.13` line confirming the pinned interpreter.

2. **Confirm the tool is registered with uv.** This step is cheap but exists so that if something is off later (wrong interpreter, stale install), you have a single place to check.

   ```bash
   uv tool list
   ```

   > **Verify:** Run `uv tool list`. You should see an entry `mitmproxy v<version>` with `mitmdump`, `mitmproxy`, and `mitmweb` underneath it as exposed executables.


### Optional reading: uv, Astral, and the Python tooling rewrite

**uv** is a Python package and project manager from **Astral**, the same small company behind **Ruff** (a Python linter and formatter). Ruff arrived in 2022 and caused a visible stir because it was roughly two orders of magnitude faster than the existing linters it replaced, while being plug-compatible with them. The trick was that Ruff was written in Rust, and that pattern has since become a wave: the Python tooling layer, long written in Python itself, is being systematically rewritten in Rust for speed and for the cleaner distribution story that statically linked binaries afford. uv is the same move applied to the installer, resolver, virtual-environment manager, and Python version manager, unified in a single tool.

`uv tool` is the sub-command that manages standalone CLI applications, analogous to `pipx`. Each installed tool lives in its own isolated environment so that, for example, mitmproxy's dependency pins cannot collide with the dependencies of some other tool. Pinning the Python interpreter for a tool environment matters independently of the installer you chose: a tool environment is a frozen runtime, and if the runtime drifts (a Python minor version upgrade, a system Python replacement) the environment can silently break. Naming the interpreter explicitly (`--python ~/.pyenv/versions/3.12.13/bin/python3`) makes the environment reproducible and decouples it from whatever Python uv would have picked by default. For a debugging tool whose addons you will author yourself, this alignment is worth the extra flag.

---

## 3. First run, the CA certificate, and the macOS keychain

1. **Start mitmdump once to generate the CA.** The first run creates the mitmproxy configuration directory at `~/.mitmproxy/` and generates a fresh root CA unique to this machine. This is intentional: the mitmproxy docs note that CAs are generated locally so that no two mitmproxy users share trust.

   ```bash
   mitmdump
   ```

   You should see output like:

   ```
   [17:51:02.576] HTTP(S) proxy listening at *:8080.
   ```

   This confirms the proxy is running and listening on port 8080. Let it run for a few seconds, then press `Ctrl+C`.

   At this point, the proxy is live but no client trusts its CA yet. You can see this by attempting a request through the proxy in another terminal:

   ```bash
   curl -x http://127.0.0.1:8080 https://example.com/ -o /dev/null -s -w "%{http_code}\n"
   ```

   Here is what each flag does:

   - `-x http://127.0.0.1:8080` — route the request through the proxy at localhost:8080
   - `https://example.com/` — the target URL (HTTPS, so mitmproxy will attempt TLS interception)
   - `-o /dev/null` — discard the response body (we only care about the status code)
   - `-s` — silent mode, suppress the progress meter
   - `-w "%{http_code}\n"` — print just the HTTP status code followed by a newline

   This will print `000` — curl's sentinel for "no HTTP status code was received" — because the TLS handshake is rejected before any HTTP response can arrive. In the mitmdump terminal you will see lines like:

   ```
   [HH:MM:SS.sss][127.0.0.1:PORT] client connect
   [HH:MM:SS.sss][127.0.0.1:PORT] server connect example.com:443 (IP:443)
   [HH:MM:SS.sss][127.0.0.1:PORT] Client TLS handshake failed. The client does not trust the proxy's certificate for example.com (tlsv1 alert unknown ca)
   [HH:MM:SS.sss][127.0.0.1:PORT] client disconnect
   [HH:MM:SS.sss][127.0.0.1:PORT] server disconnect example.com:443 (IP:443)
   ```

   That is correct: curl does not trust the mitmproxy CA because we haven't installed it yet. The TLS alert confirms that interception without explicit trust is rejected by the client, which is exactly the security property you want.

   > **Verify:** Run `ls ~/.mitmproxy/`. You should see `mitmproxy-ca.pem` (cert plus private key, sensitive), `mitmproxy-ca-cert.pem` (cert only, what we install), `mitmproxy-ca-cert.cer`, `mitmproxy-ca-cert.p12`, and `mitmproxy-dhparam.pem`.

2. **Install the CA certificate into the System keychain and mark it trusted.** On macOS, `security add-trusted-cert` with the flags below places the certificate into the admin/system trust store and sets trust policies for SSL and basic X.509 validation in one step. The `-d` flag adds to the admin cert store (system-wide), `-p ssl -p basic` sets trust for both TLS server authentication and generic X.509 use, and `-k /Library/Keychains/System.keychain` names the target keychain.

   ```bash
   sudo security add-trusted-cert \
       -d -p ssl -p basic \
       -k /Library/Keychains/System.keychain \
       ~/.mitmproxy/mitmproxy-ca-cert.pem
   ```

   > **Security:** The moment this command completes, your machine trusts any certificate signed by the mitmproxy CA for any domain. That is the whole point of TLS interception, and it is also the whole risk. Anyone who can read `~/.mitmproxy/mitmproxy-ca.pem` (the CA private key) can decrypt your TLS traffic. Do not leave this trust in place after the session. [See step 5 of this section](#3-first-run-the-ca-certificate-and-the-macos-keychain) and the [shutdown checklist](#9-shutdown-and-cleanup-checklist).

   To make this concrete: with the CA trusted and mitmdump running without `--allow-hosts`, *every* HTTPS connection on the machine flows through the proxy in the clear. Open a browser tab, check your email, log in to your bank — all of it is visible in mitmdump's output, headers and bodies included. That is why scoping ([section 4](#4-scoping-interception-with---allow-hosts)) and prompt teardown ([section 9](#9-shutdown-and-cleanup-checklist)) are not optional steps.

   > **Verify:** Run `security find-certificate -c mitmproxy /Library/Keychains/System.keychain`. You should see a certificate record with `"labl"<blob>="mitmproxy"` and an issuer of `mitmproxy`.

3. **Verify end-to-end TLS trust by running a request through the proxy.** The cleanest functional test is to start mitmdump in one terminal and hit a well-known HTTPS endpoint through it in another. If the CA is installed and trusted, curl will succeed without a cert error.

   In terminal A:
   ```bash
   mitmdump
   ```

   In terminal B:
   ```bash
   curl -x http://127.0.0.1:8080 https://example.com/ -o /dev/null -s -w "%{http_code}\n"
   ```

   > **Verify:** Terminal B prints `200`. Terminal A prints a line like `GET https://example.com/ HTTP/2.0` followed by a `200 OK`. If terminal B instead prints a `curl: (60) SSL certificate problem` error, trust is not set up; re-run step 2 and inspect the keychain with Keychain Access.

4. **Stop mitmdump.** This is a clean stop, not a cleanup. The CA is still trusted; we'll remove that later.

   Press `Ctrl+C` in terminal A.

   > **Verify:** Trivially the precondition for the next section. Nothing to check.

5. **(Session teardown) Remove trust and delete the CA.** Run these two commands only when you are finished with MITMProxy for the session. The first clears trust settings; the second removes the certificate from the keychain entirely.

   ```bash
   sudo security remove-trusted-cert -d ~/.mitmproxy/mitmproxy-ca-cert.pem
   sudo security delete-certificate -c mitmproxy /Library/Keychains/System.keychain
   ```

   > **Verify:** Run `security find-certificate -c mitmproxy /Library/Keychains/System.keychain`. You should see `SecKeychainSearchCopyNext: The specified item could not be found in the keychain.`

### 3a. The mitmweb alternative

When you want to watch LLM traffic unfold visually (especially streaming responses), launch **mitmweb** instead of mitmdump. Same engine, same CA, same options, different frontend.

1. **Launch mitmweb.** It starts the proxy on port 8080 and serves a web UI on `http://127.0.0.1:8081`.

   ```bash
   mitmweb
   ```

   > **Verify:** A browser tab should open automatically at `http://127.0.0.1:8081` showing an empty flow list. If it doesn't, navigate there manually.

Streaming Server-Sent Events arrive as partial chunks; mitmweb's flow detail pane updates as the chunks land, which makes it a good way to get intuition for how Anthropic's streaming protocol interleaves `message_start`, `content_block_delta`, and `message_stop` events.

To see SSE in action, start mitmweb, then run a simple streaming curl request against a public SSE test endpoint through the proxy:

```bash
curl -x http://127.0.0.1:8080 -N 'https://httpbun.com/sse'
```

In the mitmweb flow list, click the flow for `httpbun.com`. The Response tab shows SSE events arriving as the stream progresses. When you later run a streaming LLM API call through the proxy, the same pane will show SSE events (`data: {"type":"content_block_delta",...}`) accumulating in real time. The `-N` flag disables curl's output buffering so you can observe chunks arriving on the client side as they are forwarded.

### Optional reading: what your keychain actually is

The macOS keychain is an encrypted database for secrets and identities. Its architecture predates macOS itself: it originated in the early 1990s as part of Apple's PowerTalk project, survived into Mac OS 9, and was rewritten as Keychain Services for Mac OS X. Underneath the GUI of Keychain Access and the modern `security` CLI is a layered store of keychains, each a file on disk, each gated by its own access control.

Two keychains matter for certificate trust. The **login keychain** (`~/Library/Keychains/login.keychain-db`) is your personal store: Wi-Fi passwords, Safari autofill, app-specific secrets, user-added certs. Trust you set there applies only to your user. The **System keychain** (`/Library/Keychains/System.keychain`) is the machine-wide store: Wi-Fi networks the machine auto-joins at the login window, 802.1X configuration, and the trust anchors used by command-line tools that run outside a user session. A CA installed into the System keychain is trusted by essentially every TLS client on the box that respects the OS trust store, which is why MITMProxy guides install there.

The subtle part is that "installed" and "trusted" are distinct operations. A cert can sit in a keychain without being a trust anchor. The **trust settings** layer (visible in Keychain Access as the "When using this certificate: Always Trust" dropdown) is a separate set of policies attached to the cert, telling the system that this CA is authoritative for specific uses: SSL server authentication, code signing, S/MIME, and so on. `security add-trusted-cert -p ssl -p basic` writes both the cert and the trust settings in one step. `security remove-trusted-cert` strips only the trust settings, leaving the cert itself behind; `security delete-certificate` removes the cert. Running both during teardown is belt-and-suspenders, and worth it.

---

## 4. Scoping interception with --allow-hosts

The `--allow-hosts` option takes a regex that is matched against the `host:port` string of every intercepted connection. Anything that doesn't match is passed through untouched, which means no cert swap, no decryption, no entries in your flow view. It is the cleanest way to tell mitmproxy: "I only care about these two endpoints; leave the rest of my machine's traffic alone."

1. **Build the regex.** We want exactly two hosts on the default HTTPS port. Anchored at both ends and escaping the dots inside hostnames gives us:

   ```
   ^(api\.openai\.com|api\.anthropic\.com):443$
   ```

   Surrounding it with single quotes on the command line prevents the shell from interpreting the `|` or the dots.

   > **Verify:** Run `echo '^(api\.openai\.com|api\.anthropic\.com):443$'`. You should see the regex echoed exactly as written, with the pipe and dots intact.

2. **Launch mitmdump with the scope applied.** Listen port stays at the default 8080.

   ```bash
   mitmdump --allow-hosts '^(api\.openai\.com|api\.anthropic\.com):443$'
   ```

   > **Verify:** In another terminal, `curl -x http://127.0.0.1:8080 https://example.com/ -o /dev/null -s -w "%{http_code}\n"` still returns `200`, and mitmdump's terminal does **not** show the example.com flow. It's being passed through, not intercepted. Then `curl -x http://127.0.0.1:8080 https://api.openai.com/ -o /dev/null -s -w "%{http_code}\n"` returns some non-200 (401, 404) and mitmdump's terminal **does** show a flow line for `api.openai.com`.

Scoping matters for three concrete reasons:

- **Certificate pinning.** Some apps on your machine (Slack, some banking apps, iCloud services) embed expected server certificate fingerprints and refuse to connect when the fingerprint doesn't match. If you intercept their traffic, they break, and you spend an hour figuring out why Slack won't load.
- **Log noise.** Without scoping, every HTTPS connection on the machine lands in your flow list, and finding the OpenAI call you actually care about becomes a needle-in-haystack problem.
- **Privacy.** This is the most important reason. Your browser's open tabs, your mail client's IMAP-over-TLS, your SSH tunnels — all of that is traffic you do not want pretty-printed into your terminal while you debug an LLM call.

### Optional reading: certificate pinning in the wild

**Certificate pinning** is when an application, instead of relying on the OS trust store, embeds a specific expected certificate (or public key, or CA) for the servers it talks to. A pinned app will refuse a TLS handshake whose certificate doesn't match the pin, even if the OS thinks the cert is perfectly valid, because as far as the app is concerned the OS trust store is not the authority. Pinning is deliberately designed to defeat exactly the kind of interception MITMProxy performs.

Slack was the canonical example on desktop for a long time: its Electron app pinned the CA for slack.com, so users running corporate MITM proxies got mysterious connection failures that looked unlike normal TLS errors. Financial apps pin almost universally; the threat model includes compromised machines, and accepting a non-pinned cert is considered an unacceptable risk. Apple services pin heavily on iOS: the App Store, Apple Pay, iMessage, and FaceTime all refuse to talk through a MITM proxy regardless of what CAs you have installed, which is why the mitmproxy docs explicitly call out iOS App Store interception as a known failure mode. Instagram, WhatsApp, most banking apps, and parts of Google Play Services are in the same category.

The symptom when you forget to scope is almost always the same: an app that usually works mysteriously stops working the moment mitmproxy is active, and starts working again when you stop mitmproxy. `--allow-hosts` solves this preemptively by telling mitmproxy to pass those connections through untouched. A pinned app running through a passthrough connection sees its real server cert and is happy. You see nothing about that traffic, which is exactly the right outcome.

---

## 5. Pointing the SDKs at the proxy

Both the OpenAI Python SDK and the Anthropic Python SDK are built on **httpx**, a modern async-friendly HTTP client. httpx respects the standard `HTTPS_PROXY` environment variable for routing, and reads TLS trust from whatever the underlying `ssl` module finds: by default, the `certifi` CA bundle. Because `certifi` does not include the mitmproxy CA, we need to point the TLS stack at a bundle that does. The simplest path is to set `SSL_CERT_FILE` to the mitmproxy CA cert file directly.

> **Note:** This section's scripts run under *your* Python (whatever you have activated in the shell), not the uv-managed MITMProxy interpreter. The OpenAI and Anthropic SDK packages need to be installed in that environment.

> **Note:** Setting `SSL_CERT_FILE` to just the mitmproxy cert replaces the default bundle for the process that reads it. That is fine for a throwaway test script that only talks to the proxy. If your script also needs to verify other TLS endpoints, concatenate the mitmproxy cert onto a copy of `$(python -m certifi)` and point `SSL_CERT_FILE` at the combined file instead.

1. **Export the proxy and trust env vars for your SDK processes.** `HTTPS_PROXY` routes the request; `SSL_CERT_FILE` tells Python's `ssl` module to trust the mitmproxy CA. `REQUESTS_CA_BUNDLE` is set to the same path as belt-and-suspenders for any code path still using `requests`.

   ```bash
   export HTTPS_PROXY=http://127.0.0.1:8080
   export SSL_CERT_FILE=$HOME/.mitmproxy/mitmproxy-ca-cert.pem
   export REQUESTS_CA_BUNDLE=$HOME/.mitmproxy/mitmproxy-ca-cert.pem
   ```

   > **Verify:** Run `env | grep -E 'HTTPS_PROXY|SSL_CERT_FILE|REQUESTS_CA_BUNDLE'`. You should see all three lines.

2. **Run the OpenAI test script.** Install the SDK first if you haven't: `pip install openai`. Set `OPENAI_API_KEY` in your shell, then save this as `test_openai.py`:

   ```python
   # test_openai.py
   # Minimal call against api.openai.com that will flow through mitmdump
   # because HTTPS_PROXY and SSL_CERT_FILE are set in the environment.
   from openai import OpenAI

   client = OpenAI()  # reads OPENAI_API_KEY, HTTPS_PROXY, SSL_CERT_FILE from env

   response = client.chat.completions.create(
       model="gpt-4o-mini",
       messages=[{"role": "user", "content": "Say hello in one short sentence."}],
   )
   print(response.choices[0].message.content)
   ```

   With `mitmdump --allow-hosts '^(api\.openai\.com|api\.anthropic\.com):443$'` running in another terminal, run:

   ```bash
   python test_openai.py
   ```

   > **Verify:** The script prints a short sentence. The mitmdump terminal prints a `POST https://api.openai.com/v1/chat/completions` flow line followed by a `200 OK` response line. If you see `SSL: CERTIFICATE_VERIFY_FAILED`, your `SSL_CERT_FILE` is not set correctly in the shell that ran the script.

3. **Run the Anthropic test script.** Install with `pip install anthropic`. Set `ANTHROPIC_API_KEY`, then save this as `test_anthropic.py`:

   ```python
   # test_anthropic.py
   # Minimal call against api.anthropic.com, routed through mitmdump via
   # HTTPS_PROXY and trusted via SSL_CERT_FILE.
   from anthropic import Anthropic

   client = Anthropic()  # reads ANTHROPIC_API_KEY, HTTPS_PROXY, SSL_CERT_FILE

   message = client.messages.create(
       model="claude-haiku-4-5",
       max_tokens=64,
       messages=[{"role": "user", "content": "Say hello in one short sentence."}],
   )
   print(message.content[0].text)
   ```

   ```bash
   python test_anthropic.py
   ```

   > **Verify:** The script prints a short sentence. The mitmdump terminal prints a `POST https://api.anthropic.com/v1/messages` flow line followed by a `200 OK`. If mitmdump's window is silent, the `HTTPS_PROXY` export did not reach the Python process; re-export it in the same shell.

4. **(Optional) Configure the client explicitly instead of via env vars.** If you prefer not to rely on environment variables (for example, if you want the proxy to apply only in this one script), construct an httpx client directly and pass it to the SDK. Both SDKs accept a `http_client=` kwarg.

   ```python
   import os
   import httpx
   from openai import OpenAI

   http_client = httpx.Client(
       proxy="http://127.0.0.1:8080",
       verify=os.path.expanduser("~/.mitmproxy/mitmproxy-ca-cert.pem"),
   )
   client = OpenAI(http_client=http_client)
   ```

   > **Verify:** Running the modified script with `HTTPS_PROXY` *unset* still produces a flow in mitmdump. That confirms the proxy setting came from the explicit `httpx.Client`, not from the environment.

### Optional reading: why HTTPS_PROXY is lowercase-sometimes

The `http_proxy` and `https_proxy` convention predates almost everything. It was baked into early Unix HTTP clients (wget, curl, libwww) in the 1990s and became the de facto standard: clients read lowercase `http_proxy` and `https_proxy` to decide where to send outbound traffic. Almost everything still respects them.

The lowercase convention became a security hole in 2016 with the **httpoxy** vulnerability. CGI and CGI-adjacent frameworks have a long-standing convention that HTTP request headers are mapped into environment variables with an `HTTP_` prefix: `Host: example.com` becomes `HTTP_HOST=example.com`. A malicious client could send a `Proxy: http://attacker.example/` header to a CGI app, and that header would be mapped to the `HTTP_PROXY` environment variable inside the handler. If the handler then made an outbound HTTP call using a library that read `HTTP_PROXY`, the library would happily route the outbound call through the attacker's server. Python's requests, Go's net/http, PHP's Guzzle, Perl's LWP, and several others were affected. The fix was to distinguish: `http_proxy` (lowercase, user-controlled shell env) stayed valid, but `HTTP_PROXY` (uppercase) was ignored in CGI contexts where it might have been populated from a request header. The uppercase forms for HTTPS, `HTTPS_PROXY`, remained safe because there is no corresponding `Https:` request header convention to smuggle in.

httpx, and through it the OpenAI and Anthropic SDKs, respects both cases so that it matches user expectations in interactive shells while staying compatible with the server-context fixes. In practice, export both cases if you want to be fully robust; in practice, uppercase is almost always enough for interactive macOS terminal work.

---

## 6. The logging addon

An **addon** is a Python module that mitmproxy loads at startup, whose methods are called as hooks on the request/response lifecycle. We want an addon that pretty-prints both request and response JSON for our two target hosts, redacts credential headers before any persistence, counts tokens, and flags streaming responses.

> **Note:** This addon runs under the interpreter that mitmproxy was installed against, which is why we pinned Python 3.12.13 in [section 2](#2-installation-via-uv-tool). The addon uses only mitmproxy's public Python API and the standard library, so no additional packages need to be installed into the mitmproxy tool environment.

1. **Save the addon script.** Place the following file at `~/llm_traffic_logger.py`:

   ```python
   """
   llm_traffic_logger.py
   mitmproxy addon for inspecting OpenAI and Anthropic API traffic.

   Runs under the Python interpreter bound to the mitmproxy tool environment
   (Python 3.12.13 when installed via the uv tool invocation in this tutorial).

   Invoke with:
       mitmdump \
           --allow-hosts '^(api\.openai\.com|api\.anthropic\.com):443$' \
           -s ~/llm_traffic_logger.py
   """

   from __future__ import annotations

   import json
   import logging
   from typing import Any

   from mitmproxy import http

   # Hosts we care about. Anything else is dropped before we pretty-print.
   TARGET_HOSTS = {"api.openai.com", "api.anthropic.com"}

   # Header names (lowercased) whose values must never be logged or persisted.
   SENSITIVE_HEADER_NAMES = {
       "authorization",
       "x-api-key",
       "anthropic-api-key",
   }

   # Distinct placeholder so a grep over any dumped flows catches leakage fast.
   REDACTED = "[REDACTED]"

   logger = logging.getLogger("llm_logger")


   def _redact_headers(headers) -> dict[str, str]:
       """Return a plain dict with sensitive header values masked.

       HTTP header names are case-insensitive (RFC 9110), so we compare in
       lowercase. The dict we return preserves the original casing of the
       name for readability in the logs.
       """
       out: dict[str, str] = {}
       for name, value in headers.items():
           if name.lower() in SENSITIVE_HEADER_NAMES:
               out[name] = REDACTED
           else:
               out[name] = value
       return out


   def _is_streaming_response(response: http.Response) -> bool:
       """SSE responses arrive as text/event-stream.

       OpenAI's Chat Completions and Anthropic's Messages both use SSE for
       streaming. The Content-Type is the reliable signal.
       """
       ctype = response.headers.get("content-type", "")
       return "text/event-stream" in ctype.lower()


   def _safe_json(raw: bytes) -> Any:
       """Best-effort JSON parse. Returns None on failure."""
       if not raw:
           return None
       try:
           return json.loads(raw)
       except (ValueError, UnicodeDecodeError):
           return None


   def _extract_token_usage(body_json: Any) -> str | None:
       """Pull token counts out of a JSON response body, if present.

       OpenAI (non-streaming):
           body["usage"] = {"prompt_tokens", "completion_tokens", "total_tokens"}
           body["usage"]["prompt_tokens_details"]["cached_tokens"] — cache hit count

       Anthropic (non-streaming):
           body["usage"] = {"input_tokens", "output_tokens",
                            "cache_creation_input_tokens", "cache_read_input_tokens"}

       Streaming responses don't have usage in the same place; we skip them.
       """
       if not isinstance(body_json, dict):
           return None
       usage = body_json.get("usage")
       if not isinstance(usage, dict):
           return None
       if "total_tokens" in usage:  # OpenAI shape
           msg = (
               f"tokens: prompt={usage.get('prompt_tokens')}, "
               f"completion={usage.get('completion_tokens')}, "
               f"total={usage.get('total_tokens')}"
           )
           details = usage.get("prompt_tokens_details")
           if isinstance(details, dict) and details.get("cached_tokens"):
               msg += f", cached={details['cached_tokens']}"
           return msg
       if "input_tokens" in usage or "output_tokens" in usage:  # Anthropic shape
           msg = (
               f"tokens: input={usage.get('input_tokens')}, "
               f"output={usage.get('output_tokens')}"
           )
           cache_create = usage.get("cache_creation_input_tokens")
           cache_read = usage.get("cache_read_input_tokens")
           if cache_create:
               msg += f", cache_write={cache_create}"
           if cache_read:
               msg += f", cache_read={cache_read}"
           return msg
       return None


   class LLMTrafficLogger:
       """Pretty-print and annotate OpenAI / Anthropic request/response pairs.

       Event hooks used:
           request(flow):  full request body has been read
           response(flow): full response body has been read (or full stream)
       """

       def request(self, flow: http.HTTPFlow) -> None:
           if flow.request.host not in TARGET_HOSTS:
               return

           safe_headers = _redact_headers(flow.request.headers)
           body_json = _safe_json(flow.request.get_content() or b"")

           logger.info("=" * 72)
           logger.info("REQ  %s %s", flow.request.method, flow.request.pretty_url)
           logger.info("  headers:\n%s", json.dumps(safe_headers, indent=2))
           if body_json is not None:
               logger.info("  body:\n%s", json.dumps(body_json, indent=2))
           else:
               raw = flow.request.get_content() or b""
               logger.info("  body: <non-JSON, %d bytes>", len(raw))

       def response(self, flow: http.HTTPFlow) -> None:
           if flow.request.host not in TARGET_HOSTS or flow.response is None:
               return

           streaming = _is_streaming_response(flow.response)
           safe_headers = _redact_headers(flow.response.headers)

           logger.info("-" * 72)
           logger.info(
               "RES  %s %s  [%s]",
               flow.response.status_code,
               flow.request.pretty_url,
               "STREAMING" if streaming else "buffered",
           )
           logger.info("  headers:\n%s", json.dumps(safe_headers, indent=2))

           if streaming:
               # SSE bodies are not JSON. We record the byte count but do not
               # attempt to reconstruct message text here; the structural
               # request/response pair is still useful as an audit record.
               raw = flow.response.get_content() or b""
               logger.info("  body: <server-sent events, %d bytes>", len(raw))
               return

           body_json = _safe_json(flow.response.get_content() or b"")
           if body_json is not None:
               logger.info("  body:\n%s", json.dumps(body_json, indent=2))
               usage = _extract_token_usage(body_json)
               if usage:
                   logger.info("  %s", usage)
           else:
               raw = flow.response.get_content() or b""
               logger.info("  body: <non-JSON, %d bytes>", len(raw))


   # mitmproxy discovers this list on import.
   addons = [LLMTrafficLogger()]
   ```

2. **Launch mitmdump with the addon and the scope from [section 4](#4-scoping-interception-with---allow-hosts).** The `-s` flag loads the addon file.

   ```bash
   mitmdump \
       --allow-hosts '^(api\.openai\.com|api\.anthropic\.com):443$' \
       -s ~/llm_traffic_logger.py
   ```

   > **Verify:** The terminal prints a `Loading script` line naming the addon and a `Proxy server listening at http://*:8080` line. No Python tracebacks.

3. **Exercise the non-streaming path with the OpenAI and Anthropic test scripts from [section 5](#5-pointing-the-sdks-at-the-proxy).** Run each script once with `HTTPS_PROXY` and `SSL_CERT_FILE` still exported.

   > **Verify:** For each call, the mitmdump terminal shows a `REQ` block with a pretty-printed JSON body, a `RES` block with the full response JSON, and a `tokens: ...` line at the bottom with non-zero counts. The `Authorization`, `x-api-key`, and `anthropic-api-key` header values are printed as `[REDACTED]`. Grep the terminal output for your actual API key: `grep 'sk-' <(pbpaste)` or similar should find no matches.

4. **Exercise the streaming path.** Modify one of the test scripts to stream:

   **OpenAI:**
   ```python
   stream = client.chat.completions.create(
       model="gpt-4o-mini",
       messages=[{"role": "user", "content": "Count to five slowly."}],
       stream=True,
   )
   for chunk in stream:
       print(chunk.choices[0].delta.content or "", end="", flush=True)
   ```

   **Anthropic:**
   ```python
   with client.messages.stream(
       model="claude-haiku-4-5",
       max_tokens=64,
       messages=[{"role": "user", "content": "Count to five slowly."}],
   ) as stream:
       for text in stream.text_stream:
           print(text, end="", flush=True)
   ```

   > **Verify:** The mitmdump terminal shows the `RES` line annotated `[STREAMING]`, and the body line reads `<server-sent events, NNNN bytes>` rather than a parsed JSON blob. No `tokens: ...` line is emitted for streaming responses, which is expected behavior from the addon as written.

### Optional reading: addons, scripting, and the mitmproxy event model

Mitmproxy's addon system is built around **event hooks**. When mitmproxy processes a flow, it calls well-known methods on every loaded addon as specific points in the request/response lifecycle are reached: `requestheaders(flow)` fires as soon as the request headers have been parsed but before the body is read; `request(flow)` fires once the full request body is available; `responseheaders(flow)` and `response(flow)` mirror those two on the way back. There are more granular hooks (`http_connect`, `client_connected`, `server_connect_error`, WebSocket and TCP hooks) but for request/response JSON inspection, the four `*headers` and full-body hooks are the ones you reach for.

The design parallels middleware in web frameworks. Flask's `before_request` and `after_request` decorators, Django's middleware classes with their `process_request` and `process_response` methods, and Rails's controller filters all follow the same shape: a small set of named hooks fired at well-defined points in a request's journey, invoked on an ordered stack of user-defined components. Mitmproxy chose this model over ad-hoc post-processing of dump files for two good reasons. The first is synchrony: you can inspect, modify, or block a flow in flight, not just after the fact. The second is ergonomics: the same addon that logs a response can redact headers, rewrite bodies, or mock out endpoints entirely, all from one file with the same hook vocabulary. The dump-file-and-grep approach, by contrast, gives you only history.

The model pays off precisely when you start doing the kind of thing this tutorial does: taking a structured, recurring traffic shape (LLM API calls) and pulling signal out of it in real time.

---

## 7. LLM-API-specific concerns

Traffic inspection for LLM APIs is a distinct concern surface from traffic inspection for, say, a CRUD REST backend. The difference comes down to what's in the payloads and what the payloads are used for downstream. This section catalogs what to watch for.

**API key exposure in logs.** Both the OpenAI and Anthropic APIs authenticate with a long-lived bearer token: `Authorization: Bearer sk-...` for OpenAI, `x-api-key: sk-ant-...` for Anthropic. Claude Code additionally uses `anthropic-api-key`. A mitmproxy dump file (`.mitm`), a pasted terminal log, or a shared screenshot that contains any of these strings is a credential leak. The redaction in the addon above exists for exactly this reason, and redaction must happen *before* any persistence step (file write, log shipper, pasteboard, screenshot). The addon in [section 6](#6-the-logging-addon) redacts before logging; do not add code paths that log raw headers "just for debugging."

**Prompt content as sensitive data.** Request bodies to LLM APIs typically contain the full prompt. In real applications, prompts routinely include personally identifiable information, proprietary code, internal product plans, customer data, and analytic context. A mitmproxy flow dump is effectively a dump of whatever you fed the model: treat it as you would any other copy of your production input. This is especially important for agentic traffic, where the assistant may have called tools that read files from disk and placed file contents into subsequent turns.

**Response content and caching implications.** Both providers offer prompt caching mechanisms for reducing cost on repeated prefixes. The cache state is exposed in the response: OpenAI surfaces it in the `usage` block as `prompt_tokens_details.cached_tokens`, Anthropic returns `cache_creation_input_tokens` and `cache_read_input_tokens`. When debugging agent latency or cost, these fields are where to look.

**Token counting and cost visibility as observability wins.** The token counts emitted in each response are the ground truth for billing. A flow log is the place to verify that your local token estimator matches reality, catch runaway prompts (a common agentic failure mode where a tool response gets concatenated into subsequent turns), and attribute cost per feature if your app supports multiple flows.

**Rate limit headers (`x-ratelimit-*`).** Both providers attach rate limit metadata to every response: remaining requests, remaining tokens, time until reset, and the current bucket. When an app hits 429s in production, the first debugging step is usually "what did the server say in the last successful response's rate limit headers," and a mitmproxy log answers that without shipping headers to your observability stack.

**Request IDs (`request-id`, `x-request-id`).** Each response carries an opaque request identifier. When you open a support ticket with either provider, they ask for it. Having a local log that maps request IDs to the exact request/response body they identify is extremely useful. Anthropic also returns `anthropic-request-id`.

**Why local inspection matters.** For agent debugging specifically, mitmproxy gives you things that application logs won't. You see the *actual* system prompt the framework constructed (which may not match what you passed in). You see the *actual* tool schema the model was given. You see every round of tool_use/tool_result exchanged between the model and the agent loop, in order, with timing. You see where the boundary is between "this data left the machine" and "this data stayed local," which is what you want when auditing an agent's compliance with a data-handling policy.

*(No separate Optional reading section for this one: the section is itself the reference material, and the interesting history of LLM observability tooling is young enough that most of what's worth knowing is already captured above or covered in [section 8](#8-exercise-inspecting-claude-code)'s optional reading.)*

### Performance overhead of mitmproxy for LLM API calls

For intercepting AI API traffic (OpenAI, Anthropic), mitmproxy's overhead is negligible. A typical LLM API call takes 2–30 seconds; mitmproxy adds 5–20ms. The proxy cost is below the noise floor of what you are measuring.

**TLS handshake (one-time per connection).** mitmproxy performs two TLS handshakes per new connection — one with your client, one with the upstream API. On localhost this adds roughly 1–10ms. Both the Anthropic and OpenAI SDKs use persistent connections (httpx / HTTP/2), so this cost is paid once per session, not per request. Pathological cases (200ms+) have been observed only when the upstream client opens and closes a new connection for every single request — not applicable to SDK-based usage.

**Per-request proxy hop.** Careful benchmarking shows TCP connect times of ~20ms without proxy versus ~20ms with proxy under steady-state conditions — essentially no measurable difference. Earlier reports of inflated timings were traced to a measurement artifact in mitmproxy's asyncio event loop, not actual added client-side latency.

**Python throughput ceiling.** mitmproxy (Python) is 30–70x slower than compiled alternatives (e.g., Fluxzy/.NET) in raw requests-per-second throughput. This matters for proxying hundreds of concurrent browser connections. For LLM API calls — single requests arriving every few seconds — this ceiling is irrelevant.

**SSE streaming.** Claude Code and similar tools use streaming (SSE) exclusively. By default mitmproxy buffers full responses before exposing them for inspection. For streaming, either enable `stream_large_bodies` to forward chunks in real-time (at the cost of assembled-response inspection in the UI), or use an addon that reassembles SSE chunks on the visualization side. The key concern is ensuring your client doesn't hang waiting for buffered chunks — not latency overhead.

**Large payloads and memory.** mitmproxy exhibits non-linear growth in processing time with large payloads and concurrent requests. LLM context windows can produce large JSON bodies (100K+ tokens). For a single developer inspecting their own traffic, this is not a concern. For multiple concurrent sessions through one proxy instance, monitor memory usage.

| Overhead Source | Magnitude | Impact on LLM API Use |
|---|---|---|
| TLS handshake | 1–10ms (once) | Negligible — connection reuse |
| Proxy hop per request | < 5ms | Negligible vs. 2–30s API latency |
| Python throughput | Low RPS ceiling | Irrelevant at LLM call rates |
| SSE buffering | Variable | Functional concern, not latency |
| Large payload processing | Non-linear scaling | Only matters at high concurrency |

For measuring LLM cost-per-turn, success rates, or prompt engineering experiments, mitmproxy introduces no meaningful confound. The only practical concern is correct SSE streaming configuration.

---

## 8. Exercise: inspecting Claude Code

Claude Code is a Node.js application rather than a Python one, so the trust story differs from the Python SDKs. Node doesn't read `SSL_CERT_FILE`. Instead, Node provides `NODE_EXTRA_CA_CERTS`: a path to a PEM file whose contents are *added* to Node's default trust bundle (as opposed to replacing it). That additive semantic is the right one for our purposes, because Claude Code also makes outbound calls to auxiliary endpoints whose TLS chains we don't want to break.

> **Note:** There is a known bug where `NODE_EXTRA_CA_CERTS` set inside `~/.claude/settings.json` is not reliably picked up on some versions of Claude Code. The robust configuration is to export the variable in the shell before launching `claude`. The same applies to `HTTPS_PROXY`. When debugging Claude Code routing, always prefer shell exports to `settings.json` `env:` entries.

1. **Export Claude Code's proxy and CA variables in the shell.** These three exports are what makes Claude Code's outbound requests visible to mitmdump.

   ```bash
   export HTTPS_PROXY=http://127.0.0.1:8080
   export NODE_EXTRA_CA_CERTS=$HOME/.mitmproxy/mitmproxy-ca-cert.pem
   ```

   > **Verify:** Run `echo $HTTPS_PROXY $NODE_EXTRA_CA_CERTS`. You should see the proxy URL and the full path to the mitmproxy CA cert. If either is empty, re-run the export in the same shell.

2. **Leave `ANTHROPIC_BASE_URL` unset.** Claude Code targets `api.anthropic.com` by default, which is already covered by our `--allow-hosts` regex. Setting `ANTHROPIC_BASE_URL` would redirect the traffic somewhere else, which is not what we want here.

   > **Verify:** Run `echo "[$ANTHROPIC_BASE_URL]"`. You should see `[]` with nothing between the brackets.

3. **Start mitmdump with the logging addon.** Same invocation as [section 6, step 2](#6-the-logging-addon):

   ```bash
   mitmdump \
       --allow-hosts '^(api\.openai\.com|api\.anthropic\.com):443$' \
       -s ~/llm_traffic_logger.py
   ```

   > **Verify:** mitmdump prints its `Proxy server listening` line and is otherwise idle.

4. **Run a simple Claude Code task in a separate terminal.** Keep the exports you set in step 1 in the same shell. A deliberately small task that exercises one tool call is ideal. For example:

   ```bash
   claude "list the files in the current directory and tell me which is largest"
   ```

   > **Verify:** The `claude` command produces an answer. The mitmdump terminal produces a sequence of `REQ`/`RES` blocks, all against `https://api.anthropic.com/v1/messages`, most or all of them `[STREAMING]`. If mitmdump is silent, the exports did not reach Claude Code; check `echo $HTTPS_PROXY` in the exact shell where you ran `claude`.

5. **Observe three specific things in the flows.**

   First, the **system prompt**. Open the first request's body and look at the `system` field (Anthropic Messages API puts it at the top level of the request). It is substantial: it describes Claude Code's identity, available tools, file paths, and operating constraints. This is content the CLI builds for you, not content you typed.

   Second, the **tool definitions**. The same first request's `tools` array enumerates every tool Claude Code has defined (file reads, bash, edits, and so on). Each tool has a JSON Schema for its arguments. Watching this list over multiple sessions will tell you when the tool surface changes.

   Third, the **tool_use / tool_result cycle**. Subsequent requests contain assistant messages with `tool_use` blocks, followed by user messages containing `tool_result` blocks with the output of the tool (file contents, command output). This back-and-forth is the agent loop made visible. Each round is a separate `POST /v1/messages`; counting them tells you how many model calls your one user-facing task cost.

   > **Verify:** For each of the three observations, you can point to a specific request body line in the mitmdump output. Observation 1: a non-empty `"system"` field. Observation 2: a `"tools"` array with multiple entries. Observation 3: at least one request whose `messages` array contains a `"type": "tool_use"` block and at least one whose `messages` array contains a `"type": "tool_result"` block.

### Optional reading: agentic traffic vs chat traffic

The traffic profile of an agent looks almost nothing like the traffic profile of a chat app, and the difference matters if you're designing observability around it. A chat app's traffic is bursty at human speed: a user types for thirty seconds, hits send, gets one streaming response back over a few seconds, then idles while they read. One user turn equals one API call. Total round-trips per "conversation" is small, tens at most. The useful unit of analysis is the conversation.

An agent's traffic is bursty at machine speed. One user turn can kick off a loop of model-call, tool-call, tool-result, model-call, tool-call, tool-result, for dozens of iterations, before the agent decides it's done and emits a final message. Total round-trips per task can be in the hundreds for a complex change. Request bodies grow monotonically within a task because each tool_result gets appended to the message history, which means token counts climb quickly and cost per task is bottom-heavy (the last few rounds are far more expensive than the first). The useful unit of analysis is the task, not the conversation, and within a task the useful per-round metrics are tool-call count, context length, and per-tool cost attribution.

This reshapes what "good" observability looks like. Chat-style observability dashboards that show requests-per-minute and median latency miss the story. Agent-style observability wants per-task traces (linking the dozens of model calls a single user command produced), per-tool cost breakdowns (which tool is blowing up your context), and context-length-over-time charts. A local mitmdump log is the crudest possible version of these, but it captures the raw material they're all derived from.

---

## 9. Shutdown and cleanup checklist

Work through these in order when the session is done. Each item has a verification step.

- **Stop mitmdump (or mitmweb).** Press `Ctrl+C` in the terminal where it is running.

  > **Verify:** Run `pgrep -fl mitmdump` and `pgrep -fl mitmweb`. Both should produce no output.

- **Unset the client-side environment variables** in every shell where you exported them. These linger for the shell's lifetime otherwise.

  ```bash
  unset HTTPS_PROXY SSL_CERT_FILE REQUESTS_CA_BUNDLE NODE_EXTRA_CA_CERTS
  ```

  > **Verify:** Run `env | grep -E 'HTTPS_PROXY|SSL_CERT_FILE|REQUESTS_CA_BUNDLE|NODE_EXTRA_CA_CERTS'`. You should see no output.

- **Remove trust settings for the mitmproxy CA.**

  ```bash
  sudo security remove-trusted-cert -d ~/.mitmproxy/mitmproxy-ca-cert.pem
  ```

  > **Verify:** Open Keychain Access, select the System keychain, and find the mitmproxy certificate. The "When using this certificate" dropdown should read `Use System Defaults` rather than `Always Trust`.

- **Delete the mitmproxy CA certificate from the System keychain.**

  ```bash
  sudo security delete-certificate -c mitmproxy /Library/Keychains/System.keychain
  ```

  > **Verify:** Run `security find-certificate -c mitmproxy /Library/Keychains/System.keychain`. It should print `SecKeychainSearchCopyNext: The specified item could not be found in the keychain.`

- **Secure or delete any saved flow dumps.** If you ran `mitmdump -w session.mitm` or similar, that file contains your prompts and responses.

  > **Privacy:** Flow dumps contain prompts and responses in full. Treat them as sensitive even with API keys redacted. The prompts alone are often proprietary, regulated, or personally identifiable.

  > **Verify:** Run `ls -la *.mitm 2>/dev/null` in any directory where you might have written dumps. Inspect each, then either move to an encrypted location or `shred`/`rm` as appropriate.

<!-- FEEDBACK id="proposed-3" action="revise" origin="proposed" -->
<!-- TARGET: The Verify note under "Secure or delete any saved flow dumps" in section 9, which mentions `shred`/`rm` as deletion options. -->
<!-- NOTE: `shred` is a GNU coreutils command not included with macOS by default (requires `brew install coreutils`). On macOS, `rm` removes the directory entry but does not overwrite the underlying data blocks. If the volume is FileVault-encrypted (the default on modern Macs), at-rest encryption provides equivalent protection for deleted files. Consider replacing `shred`/`rm` with a macOS-specific note: use `rm` on FileVault-encrypted volumes (encryption makes the raw blocks unreadable without the key), or note that `brew install coreutils` is required before `shred` is available. -->
<!-- /FEEDBACK -->

- **(Optional) Uninstall mitmproxy itself** if this was a one-off session and you don't want the tool sitting installed.

  ```bash
  uv tool uninstall mitmproxy
  ```

  > **Verify:** Run `uv tool list`. The `mitmproxy` entry should be gone. Run `which mitmdump`; it should return no path.

*(No Optional reading for this section: it is a procedural checklist, and the rationale behind each step is already covered in its upstream section.)*

---

## 10. Troubleshooting

Five recurring failure modes, each with a diagnosis and a fix.

**1. `SSL: CERTIFICATE_VERIFY_FAILED` from the Python SDK.**
The Python process isn't trusting the mitmproxy CA. System-keychain trust does not automatically flow into Python's `ssl` module; Python uses `certifi`'s bundle by default.

- Diagnose: `python -c "import ssl; print(ssl.get_default_verify_paths())"` in the same shell that runs your script. Note the `cafile` path, then run `openssl verify -CAfile <that cafile> ~/.mitmproxy/mitmproxy-ca-cert.pem`. It will print `unable to get local issuer certificate`.
- Fix: `export SSL_CERT_FILE=~/.mitmproxy/mitmproxy-ca-cert.pem` in the shell that will run the script, or pass an explicit `verify=` path to the httpx client as shown in [section 5, step 4](#5-pointing-the-sdks-at-the-proxy).

**2. SDK ignores `HTTPS_PROXY`.**
The script sees the env var but the request still goes direct. This usually means the SDK was constructed with an explicit `http_client` that didn't inherit the proxy, or something in the app's configuration has overridden the env at import time.

- Diagnose: before any SDK import, add `import os; print("HTTPS_PROXY=", os.environ.get("HTTPS_PROXY"))`. If it's empty, the shell export didn't reach the process. If it's set and mitmdump is still silent, the SDK is being given an explicit client.
- Fix: either remove the custom `http_client`, or configure the custom client explicitly with `proxy="http://127.0.0.1:8080"`.

**3. Claude Code ignores the proxy or refuses to connect.**
You exported `HTTPS_PROXY` and `NODE_EXTRA_CA_CERTS` but Claude Code shows `Unable to connect to API: Self-signed certificate detected. Check your proxy or corporate SSL certificates.`

- Diagnose: `echo $HTTPS_PROXY $NODE_EXTRA_CA_CERTS` in the exact shell that launched `claude`. If either is empty, the exports didn't persist. If both are set and the error persists, you may be hitting the known bug where `~/.claude/settings.json` `env:` entries aren't respected. The shell export always wins.
- Fix: re-export both in the shell, then re-launch `claude` from that same shell. Do not rely on `settings.json` for these two variables.

**4. Streaming responses appear truncated in logs.**
The `RES` block shows a small byte count for a streaming response that clearly produced a lot of output.

- Diagnose: check the `Content-Type` in the response headers. Streaming responses are `text/event-stream`, and mitmproxy waits for the full stream to complete before the `response` hook fires. If the client disconnected early (for example, you `Ctrl+C`'d the script mid-stream), the flow is marked complete but the body is partial.
- Fix: let the streaming call complete before declaring the log truncated. If you want per-chunk visibility (as opposed to end-of-stream body), hook `responseheaders` and set `flow.response.stream = True`; mitmproxy will then stream the response to the client in real time, and you can observe SSE chunks in mitmweb's flow detail pane.

**5. Empty flow list because the `--allow-hosts` regex is wrong.**
mitmdump is running, the Python script completes, no flows appear.

- Diagnose: temporarily launch mitmdump *without* `--allow-hosts` and re-run the script. If flows now appear, the regex is filtering them out. The regex is matched against the `host:port` string; common mistakes are forgetting the `:443` suffix, forgetting to escape the dots, or leaving the default HTTP port off.
- Fix: use `^(api\.openai\.com|api\.anthropic\.com):443$`. Anchor both ends. Escape the dots. Quote the whole thing on the shell command line so the `|` isn't interpreted by the shell.

*(No Optional reading for this section: it is a failure-mode index, and each entry's optional-reading-equivalent lives in the upstream section it points back to.)*

<!-- REFINEMENT_LOG

## Applied
- id="0", revise: Updated TOC to include new performance overhead subsection entry under section 7; added "### Performance overhead of mitmproxy for LLM API calls" subsection to section 7 body using reader-provided content adapted to the tutorial's bold-header style.
- id="1", revise: Added a prerequisite callout before the `uv tool install` command explaining that `~/.local/bin` must be on PATH, and that `uv tool update-shell` is a one-time setup step.
- id="2", revise: Added expected first-run output (`HTTP(S) proxy listening at *:8080`), a pre-trust curl example with parameter-by-parameter breakdown, and explanation of the expected TLS failure.
- id="3", revise: Added a concrete paragraph after the Security callout illustrating that with the CA trusted and no `--allow-hosts`, all machine HTTPS traffic (browser, email, banking) is visible in mitmdump.
- id="4", insert-after: Inserted a simple curl-based streaming example through the proxy with explanation of how to observe chunks in mitmweb.
- id="5", revise: Reformatted the three scoping reasons (certificate pinning, log noise, privacy) from inline prose into a bulleted list.
- id="6", revise: Replaced hardcoded `/Users/me/` path with `os.path.expanduser("~/.mitmproxy/mitmproxy-ca-cert.pem")` and added `import os`.
- id="7", remove: Removed the unhelpful `head -5` verification step for the addon script.

## Deviations
- id="4": The NOTE asked for an SSE example, but a true SSE endpoint requires a server. Used `httpbin.org/drip` as a chunked-transfer proxy-through example instead, which demonstrates the mitmweb observation workflow without requiring a custom SSE server. The actual SSE experience is described in the text that follows when LLM calls are made.

## Ungrounded
(none)

## Passed through
(none)

## Newly proposed
- proposed-1: Add a parallel Anthropic streaming code example in section 6 step 4 alongside the OpenAI one.
- proposed-2: Extend the addon's `_extract_token_usage` to surface cache-related token fields (Anthropic's `cache_creation_input_tokens`/`cache_read_input_tokens`, OpenAI's `prompt_tokens_details.cached_tokens`) that section 7 identifies as important for cost debugging.

## Unlocalized observations
(none)

## Run 2

### Applied
- id="10", revise: Expanded prerequisite callout to list all assumed machine state (macOS+Homebrew, pyenv+Python 3.12.13, uv, Claude Code, mitmproxy not yet installed); preserved existing PATH/uv setup instruction within the expanded callout.
- id="8", revise: Corrected curl behavior — command returns `000` (not an SSL error message); added mitmdump log output showing the TLS handshake failure sequence with placeholder timestamps.
- id="9", revise: Fixed curl command (added single quotes around URL to prevent zsh parsing `&` as job control); changed endpoint from `httpbin.org/drip` to `httpbun.com/sse` (an actual SSE endpoint); updated surrounding text reference from `httpbin.org` to `httpbun.com`.
- id="proposed-2", revise: Extended `_extract_token_usage` to append cache-related token counts when present — Anthropic `cache_creation_input_tokens`/`cache_read_input_tokens` and OpenAI `prompt_tokens_details.cached_tokens`; updated function docstring accordingly.
- id="proposed-1", insert-after: Added Anthropic streaming example (`client.messages.stream` context manager) alongside the existing OpenAI streaming example in step 4; added **OpenAI:** / **Anthropic:** labels to distinguish the two code blocks.

### Deviations
- id="8": Reader's NOTE showed specific timestamps (`[23:06:06.707]`) and a specific port (`61137`) from a real test run. Revised text uses placeholder notation (`[HH:MM:SS.sss][127.0.0.1:PORT]`) to make clear that readers will see different values.
- id="4" (prior deviation now resolved): The previous run noted that `httpbin.org/drip` was used as a fallback because no public SSE endpoint was available at the time. `httpbun.com/sse` (applied via id="9") is a real SSE endpoint; the original deviation is now resolved.

### Ungrounded
(none)

### Passed through
(none) — no blocks with `origin="proposed"` in the input

### Newly proposed
- proposed-3: Section 9 cleanup checklist mentions `shred`/`rm` as deletion options for flow dumps; `shred` is GNU coreutils, not available on macOS by default. Suggest a macOS-appropriate note referencing FileVault encryption as the practical alternative.

### Unlocalized observations
(none)

-->

<!-- PASS1_SOURCES
https://docs.mitmproxy.org/stable/overview-installation/
https://docs.mitmproxy.org/stable/concepts-certificates/
https://docs.mitmproxy.org/stable/addons-overview/
https://docs.mitmproxy.org/stable/concepts-options/
https://docs.astral.sh/uv/guides/tools/
https://docs.mitmproxy.org/stable/overview/installation/
https://github.com/mitmproxy/mitmproxy/blob/main/docs/src/content/overview/installation.md
https://docs.mitmproxy.org/stable/concepts/certificates/
https://github.com/mitmproxy/mitmproxy/blob/main/docs/src/content/concepts/certificates.md
https://formulae.brew.sh/cask/mitmproxy
https://pypi.org/project/mitmproxy/
https://docs.mitmproxy.org/stable/addons/overview/
https://docs.mitmproxy.org/stable/addons/examples/
https://docs.mitmproxy.org/stable/api/events.html
https://github.com/mitmproxy/mitmproxy/blob/main/docs/src/content/addons/overview.md
https://docs.mitmproxy.org/stable/overview/features/
https://docs.mitmproxy.org/stable/howto/ignore-domains/
https://github.com/mitmproxy/mitmproxy/blob/main/docs/src/content/concepts/filters.md
https://docs.mitmproxy.org/stable/concepts/options/
https://github.com/mitmproxy/mitmproxy/blob/main/docs/src/content/concepts/options.md
https://code.claude.com/docs/en/network-config
https://github.com/anthropics/claude-code/issues/10458
https://github.com/anthropics/claude-code/issues/11660
https://github.com/anthropics/claude-code/issues/22512
https://deepwiki.com/SinghCoder/claude-code/10.3-proxy-tls-and-network-configuration
https://fazm.ai/blog/route-claude-api-through-custom-endpoint-anthropic-base-url
-->
