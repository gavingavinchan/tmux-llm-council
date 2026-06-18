# Installation

This is the step-by-step install path for a fresh machine or a test project.

## 1. Requirements

- `python3`
- Python package: `pyte>=0.8.2`
- Claude Code and opencode, if you want the tested two-model council
- Codex CLI, if you want to try the experimental Codex seat
- Two terminal windows

Install the Python dependency with the Python that will run `llm-bus`:

```sh
python3 -m pip install -r /path/to/tmux-llm-council/requirements.txt
```

On macOS with Homebrew Python, pip may refuse with
`externally-managed-environment`. Install into the user site for that same
Python instead:

```sh
python3 -m pip install --user --break-system-packages -r /path/to/tmux-llm-council/requirements.txt
```

Check it:

```sh
python3 -c "import pyte"
```

## 2. Install Into A Project

Clone the tool repo, then run its installer from the project where the council
will work:

```sh
git clone https://github.com/gavingavinchan/tmux-llm-council.git ~/tmux-llm-council
cd ~/my-project
~/tmux-llm-council/install.sh
```

The installer seeds `council/`, installs the `agent-signaler` and `council`
skills for both CLIs, and registers MCP config where it can. It does not install
Python packages for you; if `pyte` is missing, it warns and prints enough
information to fix it.

If you are developing this tool with itself, run the installer from the repo with
an explicit opt-in:

```sh
cd ~/tmux-llm-council
./install.sh --allow-repo-project
```

## 3. Launch

Open two terminal windows in the project directory. Both seats must be launched
from the same project directory so they use the same council logs and runtime
socket namespace.

Window 1:

```sh
~/tmux-llm-council/bin/council claude
```

Window 2:

```sh
~/tmux-llm-council/bin/council gpt
```

Experimental Codex CLI seat:

```sh
~/tmux-llm-council/bin/council codex
```

`council codex` starts Codex CLI behind `llm-bus`, but no Codex modal recognizer
is calibrated yet. Signals use the same permissive fallback as other
inconclusive screen states.

Optional: add the repo's `bin` directory to your shell `PATH`, then use the
short form `council claude` and `council gpt`.

To resume Claude's previous conversation:

```sh
~/tmux-llm-council/bin/council claude -- --continue
```

The older long form still works:

```sh
~/tmux-llm-council/llm-bus start claude
~/tmux-llm-council/llm-bus start gpt
~/tmux-llm-council/llm-bus run --handle claude -- claude
~/tmux-llm-council/llm-bus run --handle gpt -- opencode
```

## 4. Sanity Checks

From the same project directory, check that the sockets exist:

```sh
if [ -n "${XDG_RUNTIME_DIR:-}" ]; then
  ls "$XDG_RUNTIME_DIR/llm-bus"
else
  ls "/tmp/llm-bus-$(id -u)"
fi
```

Linux usually uses `XDG_RUNTIME_DIR`; macOS usually uses the `/tmp` fallback.

You should see a project-namespaced directory. Inside it, expect:

```sh
claude.sock
gpt.sock
```

Send a manual signal from one side to the other:

```sh
~/tmux-llm-council/bin/council send --to claude "[council signal | from gpt | manual] hello [/council]"
```

If the peer is idle, status should begin with `delivered`. If it is at a
recognized permission prompt or menu, status begins with `withheld`; that is the
modal blocker working. If the screen is unknown, unsupported, busy, unstable, or
otherwise inconclusive, the signal is delivered for usability and the status
includes `permissive`.

By default, this does not create `signals.log`, `withheld.log`, or screen text
captures. Optional local diagnostics are explicit:

```sh
COUNCIL_HISTORY=1                 # write signals.log
COUNCIL_DEBUG_WITHHOLD=1          # write withheld.log, including permissive sends
COUNCIL_DEBUG_SCREEN_CAPTURE=1    # include rendered screen text captures
```

## 5. Another-Machine Test Checklist

Run these before calling the install good:

```sh
python3 -m pytest -q
bash -n install.sh
python3 -m compileall -q llm_bus server tests
```

Then do a live smoke test:

1. Install into a small test project.
2. Start Claude and opencode with `bin/council claude` and `bin/council gpt`.
3. Send `gpt -> claude` with `bin/council send`.
4. Send `claude -> gpt` with `send_signal` or `bin/council send`.
5. Confirm a round trip with bracketed council signals.
6. Confirm a withheld case by opening a slash menu or permission prompt and sending a signal.
7. Confirm a permissive case by sending to an unrecognized fake/test screen and checking for `delivered ... permissive`.

Do not bypass a withheld signal. Permission prompts must remain user-controlled.
