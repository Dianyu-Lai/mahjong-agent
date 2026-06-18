from __future__ import annotations

import argparse
import json

from mahjong_agent.engines.config import EngineConfigError, parse_engine_command
from mahjong_agent.engines.mortal_smoke import (
    MortalSmokeConfig,
    MortalSmokeError,
    run_mortal_smoke,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run a local smoke check for a Mortal/mjai-compatible command."
    )
    parser.add_argument(
        "--replay",
        required=True,
        help="Path to an mjai JSONL replay file.",
    )
    parser.add_argument(
        "--actor",
        type=int,
        default=0,
        help="Seat index to analyze.",
    )
    parser.add_argument(
        "--command",
        required=True,
        help="User-provided Mortal/mjai command. Parsed with shlex; shell=True is not used.",
    )
    parser.add_argument(
        "--cwd",
        default=None,
        help="Optional working directory for directory-based mjai bots.",
    )
    parser.add_argument(
        "--engine-kind",
        choices=("mjai-process", "mortal"),
        default="mjai-process",
        help="External engine adapter kind to smoke test.",
    )
    parser.add_argument(
        "--lifecycle",
        choices=("one-shot", "persistent"),
        default="one-shot",
        help="Subprocess lifecycle mode.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="Subprocess timeout in seconds.",
    )
    parser.add_argument(
        "--no-validate",
        action="store_true",
        help="Skip table validation after each replay event.",
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="Print a compact human-readable summary instead of JSON.",
    )
    args = parser.parse_args(argv)

    try:
        command = parse_engine_command(args.command)
        result = run_mortal_smoke(
            MortalSmokeConfig(
                command=command,
                replay_path=args.replay,
                actor=args.actor,
                engine_kind=args.engine_kind,
                lifecycle=args.lifecycle,
                timeout_seconds=args.timeout,
                validate=not args.no_validate,
                cwd=args.cwd,
            )
        )
    except (EngineConfigError, MortalSmokeError) as exc:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": {
                        "code": getattr(exc, "code", exc.__class__.__name__),
                        "message": getattr(exc, "message", str(exc)),
                    },
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 2

    data = result.to_dict()
    if args.summary:
        print(_summary(data))
    else:
        print(json.dumps(data, ensure_ascii=False, indent=2))

    return 2 if result.configuration_error is not None else 0


def _summary(data: dict) -> str:
    parts = [
        f"ok={data['ok']}",
        f"engine={data['engine_kind']}",
        f"lifecycle={data['lifecycle']}",
        f"events={data['events_applied']}",
        f"predictions={data['predictions_attempted']}",
        f"usable={data['usable_decisions']}",
        f"invalid={data['invalid_decisions']}",
    ]
    if data.get("latest_engine_validation_status"):
        parts.append(f"latest={data['latest_engine_validation_status']}")
    if data.get("latest_engine_diagnostic"):
        parts.append(f"diagnostic={data['latest_engine_diagnostic']}")
    return " ".join(parts)


if __name__ == "__main__":
    raise SystemExit(main())
