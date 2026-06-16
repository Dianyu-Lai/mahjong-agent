import json
import os
import sys


def main() -> int:
    count = 0
    for line in sys.stdin:
        count += 1
        events = json.loads(line)
        print(
            json.dumps(
                {
                    "type": "dahai",
                    "actor": int(os.environ.get("MJAI_BOT_ACTOR", "0")),
                    "pai": "5m",
                    "count": count,
                    "event_count": len(events),
                    "pid": os.getpid(),
                }
            ),
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
