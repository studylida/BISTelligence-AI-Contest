"""Install a built wheel and locked runtime dependencies outside the checkout.

This script is intentionally stdlib-only. It invokes uv from the CI environment,
but the actual CLI/Skill checks run in a new virtual environment with no editable
project, no development dependencies, and no source-tree import fallback.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist-dir", type=Path, default=Path("dist"))
    args = parser.parse_args()
    wheels = sorted(args.dist_dir.resolve().glob("tech_review_skill-*.whl"))
    if len(wheels) != 1:
        raise SystemExit("Expected exactly one freshly built tech-review-skill wheel.")
    uv = shutil.which("uv")
    if not uv:
        raise SystemExit("uv is required to install the locked runtime dependencies.")
    checkout = Path(__file__).resolve().parents[2]
    smoke = Path(__file__).with_name("smoke_installed.py").resolve()
    with tempfile.TemporaryDirectory(prefix="tech-review-wheel-") as temporary:
        root = Path(temporary)
        requirements = root / "runtime-requirements.txt"
        subprocess.run(
            [uv, "export", "--locked", "--no-dev", "--no-emit-project", "--format", "requirements.txt",
             "--output-file", str(requirements), "--project", str(checkout), "--quiet"],
            cwd=root, check=True,
        )
        environment = root / "environment"
        subprocess.run([uv, "venv", "--python", sys.executable, str(environment)], cwd=root, check=True)
        python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        subprocess.run(
            [uv, "pip", "install", "--python", str(python), "--require-hashes", "-r", str(requirements)],
            cwd=root, check=True,
        )
        subprocess.run([uv, "pip", "install", "--python", str(python), "--no-deps", str(wheels[0])],
                       cwd=root, check=True)
        # -I blocks the invoking checkout and PYTHONPATH from supplying imports.
        clean_env = {key: value for key, value in os.environ.items()
                     if key not in {"PYTHONPATH", "PYTHONHOME", "PYTHONOPTIMIZE", "VIRTUAL_ENV"}}
        clean_env["PYTHONUTF8"] = "1"
        subprocess.run([str(python), "-I", str(smoke), "--checkout", str(checkout)],
                       cwd=root, env=clean_env, check=True, timeout=120)


if __name__ == "__main__":
    main()
