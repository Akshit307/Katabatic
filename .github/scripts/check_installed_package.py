"""Check that an installed katabatic package works the way a user would use it.

Used by the release pipeline (.github/workflows/release.yml) after installing
katabatic into a fresh environment, either from the wheel it just built or from
TestPyPI. Run it from outside the repository so the local source tree can't be
imported by mistake:

    EXPECTED_VERSION=1.2.0rc1 python .github/scripts/check_installed_package.py

Checks, in order:
  1. the installed version is the expected one;
  2. no Git or URL dependencies (PyPI rejects them);
  3. the bundled car.csv dataset ships with the package;
  4. a Histogram model trains on it, samples 100 rows and runs evaluate().

Exits with status 1 on the first failed check.
"""

from __future__ import annotations

import os
import sys
import tempfile
from importlib import metadata
from importlib.resources import files


def fail(message: str) -> None:
    print(f"FAIL {message}")
    sys.exit(1)


def main() -> None:
    expected = os.environ.get("EXPECTED_VERSION", "").strip()
    if not expected:
        fail("EXPECTED_VERSION is not set")

    installed = metadata.version("katabatic")
    if installed != expected:
        fail(f"installed version {installed}, expected {expected}")
    print(f"PASS version {installed}")

    direct = [r for r in (metadata.requires("katabatic") or []) if " @ " in r or "git+" in r]
    if direct:
        fail(f"Git/URL dependencies are rejected by PyPI: {direct}")
    print("PASS no Git/URL dependencies")

    import pandas as pd

    df = pd.read_csv(files("katabatic.datasets") / "car.csv")
    if df.empty:
        fail("bundled dataset car.csv is empty")
    print(f"PASS bundled dataset car.csv ({df.shape[0]} rows)")

    from katabatic.models.histogram import HistogramModel

    work = tempfile.mkdtemp()
    df.to_csv(os.path.join(work, "train_full.csv"), index=False)
    model = HistogramModel(random_state=42).train(work, synthetic_dir=os.path.join(work, "synthetic"))
    synthetic = model.sample(100, seed=42)
    if len(synthetic) != 100 or list(synthetic.columns) != list(df.columns):
        fail(f"sample() returned {len(synthetic)} rows with columns {list(synthetic.columns)}")
    print("PASS train + sample (histogram)")

    report = model.evaluate(df, target_col=df.columns[-1], dimensions=["fidelity"])
    if not getattr(report, "dimension_scores", None):
        fail("evaluate() returned no scores")
    print(f"PASS evaluate() {report.dimension_scores}")


if __name__ == "__main__":
    main()
