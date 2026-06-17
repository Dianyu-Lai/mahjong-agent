from __future__ import annotations

import argparse
import json
import sys
import time


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode",
        choices=(
            "ok",
            "full",
            "malformed",
            "sleep",
            "exit",
            "mortal_raw_ok",
            "mortal_raw_aliases",
            "mortal_raw_candidates_only",
            "mortal_raw_missing_action",
            "mortal_raw_bad_candidate",
            "mortal_raw_nonfinite_score",
            "mortal_raw_empty",
        ),
        default="ok",
    )
    parser.add_argument("--sleep-seconds", type=float, default=2.0)
    args = parser.parse_args()

    if args.mode == "exit":
        return 0

    for line in sys.stdin:
        if args.mode == "sleep":
            time.sleep(args.sleep_seconds)
            continue
        if args.mode == "malformed":
            print("{not-json", flush=True)
            continue

        request_payload = json.loads(line)
        request = request_payload["request"]
        action = _first_action(request)
        tile = action.get("pai")
        if args.mode == "full":
            response = {
                "type": "engine_result",
                "result": {
                    "ok": True,
                    "request_id": request["request_id"],
                    "decision": {
                        "request_id": request["request_id"],
                        "engine_name": "mock-mortal-process",
                        "engine_version": "fixture",
                        "actor": request["actor"],
                        "recommended_action": action,
                        "candidates": [action],
                        "confidence": None,
                        "diagnostics": {
                            "status": "ok",
                            "latency_ms": 1.0,
                            "warnings": [],
                            "errors": [],
                            "raw": None,
                        },
                    },
                    "diagnostics": {
                        "status": "ok",
                        "latency_ms": 1.0,
                        "warnings": [],
                        "errors": [],
                        "raw": None,
                    },
                },
            }
        elif args.mode == "mortal_raw_ok":
            response = {
                "type": "mortal",
                "action": tile,
                "score": 0.42,
                "candidates": [
                    {"action": tile, "score": 0.42, "rank": 1},
                    {"action": "5m", "score": 0.31, "rank": 2},
                ],
                "metadata": {"model": "fixture-mortal"},
            }
        elif args.mode == "mortal_raw_aliases":
            response = {
                "best_action": {
                    "action_type": "discard",
                    "tile": tile,
                    "actor": request.get("actor", 0),
                },
                "q": 1.25,
                "actions": [
                    {
                        "decision": {"type": "dahai", "pai": tile},
                        "value": 1.25,
                        "index": 2,
                        "info": {"source": "aliases"},
                    },
                    {"decision": "5m", "prob": 0.4, "index": 3},
                ],
                "meta": {"model": "fixture-aliases"},
            }
        elif args.mode == "mortal_raw_candidates_only":
            response = {
                "action_scores": {
                    tile: 0.9,
                    "5m": 0.2,
                },
                "info": {"model": "fixture-candidates-only"},
            }
        elif args.mode == "mortal_raw_missing_action":
            response = {
                "type": "mortal",
                "score": 0.5,
                "candidates": [{"score": 0.5}],
            }
        elif args.mode == "mortal_raw_bad_candidate":
            response = {
                "type": "mortal",
                "action": tile,
                "candidates": [
                    {"action": tile, "score": 0.5},
                    {"action": 123, "score": 0.4},
                    {"action": tile, "score": 0.3},
                ],
            }
        elif args.mode == "mortal_raw_nonfinite_score":
            response = {
                "type": "mortal",
                "action": tile,
                "score": float("nan"),
                "candidates": [
                    {"action": tile, "score": float("inf")},
                ],
            }
        elif args.mode == "mortal_raw_empty":
            response = {
                "type": "mortal",
            }
        else:
            response = {
                "ok": True,
                "recommended_action": action,
                "candidates": [],
            }
        print(json.dumps(response, sort_keys=True, separators=(",", ":")), flush=True)
    return 0


def _first_action(request: dict) -> dict:
    legal_actions = request.get("legal_actions")
    if isinstance(legal_actions, list) and legal_actions:
        first = legal_actions[0]
        if isinstance(first, dict):
            return {
                "type": first.get("action_type", "dahai"),
                "actor": request.get("actor", 0),
                "pai": first.get("tile"),
                "score": 0.5,
            }
    return {"type": "none", "actor": request.get("actor", 0)}


if __name__ == "__main__":
    raise SystemExit(main())
