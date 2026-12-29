"""Rapport JSON minimal sans traces contenant des requêtes ou identifiants."""
import json
import os
import sys
import unittest
from pathlib import Path

root = Path.cwd()
sys.path[:0] = [str(root), str(root / "tests")]
folder, pattern = sys.argv[1:]
if not os.environ.get("TEST_DATABASE_URL"):
    raise SystemExit("Base de test isolée requise")
suite = unittest.defaultTestLoader.discover(folder, pattern)
result = unittest.TestResult()
suite.run(result)
info = {"total": result.testsRun, "skipped": len(result.skipped),
        "failed": [case.id() for case, _ in result.failures + result.errors]}
Path("evidence").mkdir(exist_ok=True)
Path("evidence", Path(folder).name + ".json").write_text(json.dumps(info))
print(info)
sys.exit(int(not result.testsRun or not result.wasSuccessful() or bool(result.skipped)))
