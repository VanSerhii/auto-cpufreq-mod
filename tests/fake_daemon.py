"""The real service with made-up registers: fake_daemon.py --test-root DIR"""
import os
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parent.parent), str(Path(__file__).parent)]

from acfm import daemon  # noqa: E402
from acfm.core import engine, programs  # noqa: E402
from machines import FakeMsr, board_chip  # noqa: E402

root = Path(sys.argv[sys.argv.index("--test-root") + 1])
daemon.test_driver = lambda name: board_chip(root) if name == "it87" else None
engine.Msr = FakeMsr
if "ACFM_FAST" in os.environ:
    programs.SECONDS = 1
sys.exit(daemon.main())
