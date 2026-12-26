"""For check.ps1: the installed ClipChaser, which takes the setup program given to it for a newer release."""

import hashlib
import sys
from pathlib import Path

from clipchaser import __main__, updates

setup = Path(sys.argv.pop(1))
updates.latest = lambda: {"version": "99.0.0", "setup": setup.as_uri(), "sha256": hashlib.sha256(setup.read_bytes()).hexdigest()}
__main__.main()
