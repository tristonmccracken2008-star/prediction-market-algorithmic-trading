"""Run every example in order. Stops at the first failure."""

import subprocess
import sys
from pathlib import Path

for script in sorted(Path(__file__).parent.glob("[0-9][0-9]_*.py")):
    print(f"\n=== {script.name}")
    subprocess.run([sys.executable, str(script)], check=True)
