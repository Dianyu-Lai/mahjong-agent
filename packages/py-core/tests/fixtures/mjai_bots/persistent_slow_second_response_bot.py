import json
import sys
import time


def main() -> int:
    for index, _line in enumerate(sys.stdin):
        if index == 1:
            time.sleep(2.0)
        print(json.dumps({"type": "dahai", "pai": "5m"}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
