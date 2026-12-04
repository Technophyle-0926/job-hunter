# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""v1 compatibility: `python hunt.py fetch` etc. still work and map to the new `jh` commands."""
import sys

MAP = {"fetch": ["jobs", "fetch"], "list": ["jobs", "list"], "review": ["jobs", "review"], "apply": ["jobs", "apply"],
       "mark": ["jobs", "mark"], "report": ["jobs", "report"], "rescore": ["jobs", "rescore"], "stats": ["stats"],
       "gigs": ["gigs"]}

if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] in MAP:
        args = MAP[args[0]] + args[1:]
        print(f"(hunt.py is the old name: this is `jh {' '.join(args)}`)", file=sys.stderr)
    sys.argv = ["jh"] + args
    from jobhunter.interface.cli import main
    main()
