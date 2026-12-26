"""Call the pinned upstream solver with project-owned accounting bindings."""
import json
import sys

sys.path[0:0] = ["/symbolic", "/counterflow"]
from check import main


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as source:
        sys.stdin = source
        main()
