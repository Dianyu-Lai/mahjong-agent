import json
import sys


def main() -> int:
    for index, _line in enumerate(sys.stdin):
        if index == 0:
            print(json.dumps({"type": "dahai", "pai": "5m"}), flush=True)
            return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
