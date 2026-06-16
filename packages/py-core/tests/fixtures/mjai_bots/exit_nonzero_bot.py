import sys

_ = sys.stdin.readline()
print("intentional failure", file=sys.stderr, flush=True)
raise SystemExit(7)
