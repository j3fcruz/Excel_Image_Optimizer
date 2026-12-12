import shutil, sys, tempfile, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.fixtures.generate_fixtures import build  # noqa: E402

_FX = None


def fixtures() -> dict:
    global _FX
    if _FX is None:
        d = Path(tempfile.mkdtemp(prefix="phd_fx_"))
        _FX = build(d)
    return _FX


class TmpCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="phd_t_"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.fx = fixtures()
