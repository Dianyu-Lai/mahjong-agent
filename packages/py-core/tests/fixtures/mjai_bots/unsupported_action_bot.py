import json
import os
import sys

events = json.loads(sys.stdin.readline())
_ = events
actor = int(os.environ.get("MJAI_BOT_ACTOR", "0"))
print(json.dumps({"type": "chi", "actor": actor, "pai": "3m"}), flush=True)
