import json
import sys

_ = json.loads(sys.stdin.readline())
print("diagnostic line on stderr", file=sys.stderr, flush=True)
print(json.dumps({"type": "dahai", "pai": "1p"}), flush=True)
