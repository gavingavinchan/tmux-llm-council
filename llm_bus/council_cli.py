"""Friendly council command wrapper around llm-bus."""

import sys

from .cli import main as llm_bus_main


HELP = """usage: council <command> [args]

Common commands:
  council claude [-- <claude args>]   start Claude Code behind llm-bus
  council gpt [-- <opencode args>]    start opencode behind llm-bus
  council codex [-- <codex args>]     start Codex CLI behind llm-bus
  council send --to <peer> "message"  send a one-line signal

Optional local diagnostics are off by default:
  COUNCIL_HISTORY=1                 write signals.log
  COUNCIL_DEBUG_WITHHOLD=1          write withheld.log
  COUNCIL_DEBUG_SCREEN_CAPTURE=1    include rendered screen text captures

Lower-level llm-bus commands are still available:
  council run ...
  council start ...
"""


def map_args(argv):
    argv = list(argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        return None
    command = argv[0]
    rest = argv[1:]
    if command in ("claude", "gpt", "opencode", "codex"):
        return ["start", command, *rest]
    if command in ("send", "run", "start"):
        return [command, *rest]
    raise SystemExit(f"unknown council command: {command}\n\n{HELP}")


def main(argv=None):
    mapped = map_args(sys.argv[1:] if argv is None else argv)
    if mapped is None:
        print(HELP, end="")
        return 0
    return llm_bus_main(mapped)


if __name__ == "__main__":
    raise SystemExit(main())
