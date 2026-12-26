#!/bin/python3.12 -I
"""Provide hevm's single pinned Z3 subprocess without installing a shell."""
import os
from pathlib import Path
import sys


REQUEST = ("-c", 'ulimit -t 2; ulimit -v 1048576; exec "$0" "$@"', "z3", "-st", "-in")
SOLVER = ("/bin/z3", "-st", "-in")


def solver_arguments(request):
    return SOLVER if tuple(request) == REQUEST else None


if __name__ == "__main__":
    if Path(sys.argv[0]).name == "sh":
        arguments = solver_arguments(sys.argv[1:])
        if arguments is None:
            sys.exit(126)
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
        resource.setrlimit(resource.RLIMIT_AS, (1048576 * 1024, 1048576 * 1024))
        os.execv(arguments[0], arguments)
    os.environ["PATH"] = "/hevm/bin:/bin"
    os.execv("/bin/hevm", ("/bin/hevm", *sys.argv[1:]))
