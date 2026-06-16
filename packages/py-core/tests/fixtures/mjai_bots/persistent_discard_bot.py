import json
import os
import sys


def main() -> int:
    for _line in sys.stdin:
        print(
            json.dumps(
                {
                    "type": "dahai",
                    "actor": int(os.environ.get("MJAI_BOT_ACTOR", "0")),
                    "pai": "5m",
                }
            ),
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
