import json
import os
import sys


def main() -> int:
    actor = int(os.environ.get("MJAI_BOT_ACTOR", "0"))
    for line in sys.stdin:
        events = json.loads(line)
        _ = events
        print(
            json.dumps({"type": "dahai", "actor": actor, "pai": "9m"}),
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
