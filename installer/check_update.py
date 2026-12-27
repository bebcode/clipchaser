"""For check.ps1: the installed ClipChaser, which takes the zip given to it for a newer release."""

import hashlib
import sys
from pathlib import Path

from clipchaser import __main__, updates

release = Path(sys.argv.pop(1))
updates.latest = lambda: {"version": "99.0.0", "files": {
    "ClipChaser-99.0.0.zip": (release.as_uri(), hashlib.sha256(release.read_bytes()).hexdigest())}}
__main__.main()
