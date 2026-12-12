"""Run a Soar agent against one level of the puzzle engine.

    python scripts/soar_env.py python environment/run.py --level 01-first-steps \
        --agent environment/test-agent/baba-io.soar --max-moves 200 [--kernel lite]

`--kernel lite` (or BABA_KERNEL=lite) runs on Soar-Lite-Rust instead of Soar 9.6.6;
see environment/kernel.py.

`scripts/soar_env.py` puts the project root, soar-env-factory, pysoarlib and
SOAR_HOME on the path. The harness never halts Soar: the agent halts itself on
`^gameover true`, and the run is bounded by --max-decisions (C-05, C-06).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from environment import kernel  # noqa: E402

if __name__ == "__main__" and "--kernel" in sys.argv:
    kernel.select(sys.argv[sys.argv.index("--kernel") + 1])
else:
    kernel.select()

from pysoarlib.Config import Config  # noqa: E402
from pysoarlib.SoarClient import SoarClient  # noqa: E402

from environment.adapter import LEVELS, BabaAdapter  # noqa: E402
from environment.connector import BabaConnector  # noqa: E402


def run(level: str, agent: Path, max_moves: int | None, max_decisions: int,
        srand: int, port: int = 0, show_state: bool = False, verbose: bool = False,
        then: list[str] | None = None, before: list[str] | None = None) -> dict:
    adapter = BabaAdapter(variant=level)
    adapter.reset(seed=None)
    client = SoarClient(config=Config(
        agent_name="agent",
        agent_source=agent,
        source_output="none",
        spawn_debugger=False,
        write_to_stdout=verbose,
        kernel_port=port,
    ))
    connector = BabaConnector(client, adapter, max_moves=max_moves,
                              max_decisions=max_decisions, verbose=verbose,
                              show_state=show_state)
    client.add_connector("env", connector)
    client.connect()
    try:
        client.execute_command(f"srand {srand}", False)
        for cmd in before or []:   # Soar commands before the run, e.g. a watch level (debugging)
            print(client.agent.ExecuteCommandLine(cmd))
        # Slack beyond the cap lets the agent see ^gameover and halt itself.
        # With --then, stop just short of the cap, before the harness ends the episode, to inspect the agent.
        client.agent.RunSelf(max_decisions - 1 if then else max_decisions + 50)
        for cmd in then or []:   # Soar commands to inspect the agent where the run stopped (debugging)
            print(f"--- {cmd}\n" + client.agent.ExecuteCommandLine(cmd))
        # Read the counters before kill(), which re-initializes the connector.
        result = adapter.outcome()
        result.update(
            moves=connector.moves,
            decisions=connector.decisions,
            stop_reason=connector.stop_reason,
            statuses={s: connector.statuses.count(s) for s in set(connector.statuses)},
            errors=connector.errors,
            objects_created=connector.objects.created,
            objects_removed=connector.objects.removed,
            srand=srand,
            kernel=kernel.selected(),
        )
    finally:
        client.kill()
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--level", default=LEVELS[0], choices=LEVELS)
    ap.add_argument("--agent", type=Path, default=ROOT / "environment/test-agent/baba-io.soar")
    ap.add_argument("--max-moves", type=int, default=200)
    ap.add_argument("--max-decisions", type=int, default=2000)
    ap.add_argument("--srand", type=int, default=7)
    ap.add_argument("--kernel", choices=("soar", "lite"), default=kernel.selected(),
                    help="Soar 9.6.6 (default) or Soar-Lite-Rust; chosen before pysoarlib loads")
    ap.add_argument("--port", type=int, default=0, help="12121 for live MCP debugging")
    ap.add_argument("--show-state", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--then", action="append", default=[], metavar="CMD",
                    help="a Soar command to run where the run stopped, e.g. 'print --depth 2 s1' (repeatable)")
    ap.add_argument("--before", action="append", default=[], metavar="CMD",
                    help="a Soar command to run before the run starts, e.g. 'watch 4' (repeatable)")
    args = ap.parse_args(argv)
    result = run(args.level, args.agent, args.max_moves, args.max_decisions,
                 args.srand, args.port, args.show_state, args.verbose, args.then, args.before)
    for k, v in result.items():
        print(f"{k}: {v}")
    return 0 if not result["errors"] else 1


if __name__ == "__main__":
    sys.exit(main())
