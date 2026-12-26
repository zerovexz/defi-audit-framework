"""Invoke the staged Vyper compiler without site-packages or entrypoint scripts."""
import sys

sys.path.insert(0, "/packages/vyper")



if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--standard-json":
        from vyper.cli.vyper_json import _parse_cli_args

        del sys.argv[1]
    else:
        from vyper.cli.vyper_compile import _parse_cli_args

    _parse_cli_args()
