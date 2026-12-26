"""Run one allowlisted Staticcheck rule with local-only Go configuration."""
import os
from pathlib import Path
import sys


if __name__ == "__main__":
    os.chdir("/models/go-input")
    vendor_mode = Path("vendor/modules.txt").is_file()
    argv = ("/bin/staticcheck", "-tests=false", "-checks=SA4006", "-f=json", "./...")
    if sys.argv[1:] == ["dependencies"] and vendor_mode:
        template = '{{if not .Standard}}{{printf "%s\\t%s" .ImportPath .Dir}}{{end}}'
        argv = ("/go/bin/go", "list", "-deps", "-f", template, "./...")
    elif sys.argv[1:]:
        sys.exit(72)
    os.execve(argv[0], argv, {"PATH": "/go/bin:/bin", "HOME": "/scratch", "TMPDIR": "/scratch", "LANG": "C.UTF-8",
                            "GOROOT": "/go", "GOTOOLCHAIN": "local", "GOENV": "off", "GOWORK": "off",
                            "GOPROXY": "off", "GOSUMDB": "off", "GONOPROXY": "none", "GOVCS": "*:off",
                            "GOCACHE": "/scratch/go-cache", "GOMODCACHE": "/scratch/go-modcache",
                            "GOMAXPROCS": "1", "CGO_ENABLED": "0", "GOTELEMETRY": "off",
                            "GOFLAGS": "-mod=vendor" if vendor_mode else "-mod=readonly"})
