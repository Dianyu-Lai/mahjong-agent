import json
import sys

_ = json.loads(sys.stdin.readline())
print(json.dumps({"type": "none"}), flush=True)
