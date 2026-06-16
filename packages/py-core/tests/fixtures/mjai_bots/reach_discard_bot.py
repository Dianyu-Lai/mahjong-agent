import json
import os
import sys

events = json.loads(sys.stdin.readline())
_ = events
actor = int(os.environ.get("MJAI_BOT_ACTOR", "0"))
print(json.dumps({"type": "reach", "actor": actor, "pai": "5m"}), flush=True)
