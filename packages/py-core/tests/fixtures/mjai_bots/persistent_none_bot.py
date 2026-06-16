import json
import sys


def main() -> int:
    for _line in sys.stdin:
        print(json.dumps({"type": "none"}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
