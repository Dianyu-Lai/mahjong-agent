import json
import os
import sys


def main() -> int:
    actor = int(os.environ.get("MJAI_BOT_ACTOR", "0"))
    drawn_tile = None
    for line in sys.stdin:
        events = json.loads(line)
        reaction = {"type": "none", "actor": actor}
        for event in events:
            if event.get("type") == "tsumo" and event.get("actor") == actor:
                drawn_tile = event.get("pai")
                reaction = {
                    "type": "dahai",
                    "actor": actor,
                    "pai": drawn_tile,
                    "tsumogiri": True,
                }
            elif event.get("type") == "reach" and event.get("actor") == actor:
                reaction = {
                    "type": "dahai",
                    "actor": actor,
                    "pai": drawn_tile,
                    "tsumogiri": True,
                }
        print(json.dumps(reaction), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
