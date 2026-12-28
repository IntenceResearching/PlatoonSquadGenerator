"""Run the inherited v172 panel/model/render checks against the v173 overlay.

The harness is intentionally shared: it loads the real Lua files from the
``MOD172`` constant at run time.  Keeping the patch active for the whole test
also covers the few cases that read that constant directly.
"""

import unittest
from pathlib import Path
from unittest.mock import patch

import test_v172_panel as base


ROOT = Path(__file__).resolve().parents[1]
MOD173 = ROOT / 'experiments/rally-173/PlatoonSquadGenerator'


class V173OverlayMixin:
    def setUp(self):
        self._v173_overlay = patch.object(base, 'MOD172', MOD173)
        self._v173_overlay.start()
        self.addCleanup(self._v173_overlay.stop)
        super().setUp()


class V173ModelTests(V173OverlayMixin, base.V172ModelTests):
    pass


class V173PanelTests(V173OverlayMixin, base.V172PanelTests):
    pass


class V173RenderTests(V173OverlayMixin, base.V172RenderTests):
    pass


if __name__ == '__main__':
    unittest.main()
