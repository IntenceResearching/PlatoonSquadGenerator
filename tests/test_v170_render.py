"""v170: на панели не должно быть двух видимых контролов в одном месте.

Снимок владельца №2 (2026-12-27, `docs/evidence/owner-2026-12-27-trajectory-pile.png`):
на «Точках» пустые ячейки лежат поверх ряда «Точка / Убрать точку», на «Зоне» —
поверх кнопок обводки и слияния. Это не геометрия: полосы у под-вкладок разные,
но шесть ячеек «Выбора» (три экспериментала и пять отрядов), созданные в v167,
не были перечислены в `S.trajectorySubControls`, поэтому `SubVisible` их не
скрывал — они висели на каждой под-вкладке.

Статический `tools/check_ui_layout.py` тут молчит по устройству: он знает, что
наборы под-вкладок взаимоисключающие, и не проверяет, что код действительно
скрывает чужой набор. Поэтому проверка идёт запуском панели на заглушках Maui:
для каждой вкладки и каждой под-вкладки берутся **видимые** контролы и
сравниваются их прямоугольники.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))

import test_playtest_integration as integration  # noqa: E402

NEWEST = ROOT / 'experiments/rally-170/PlatoonSquadGenerator'
BEFORE = ROOT / 'experiments/rally-169/PlatoonSquadGenerator'

TABS = ('groups', 'overview', 'squads', 'trajectory')
SUBTABS = ('points', 'groups', 'zone', 'pick')

VISIBLE = """
local out={}
for _,c in ipairs(controls) do
  if not c.hidden and c.psgName and c.psgName~='' then
    out[#out+1]=string.format('%s|%d|%d|%d|%d',c.psgName,
      c.Left(),c.Right(),c.Top(),c.Bottom())
  end
end
return table.concat(out,'\\n')"""


def boot(module):
    class Boot(integration.PlaytestUITests):
        runTest = lambda self: None

    with patch.object(integration, 'MOD', module):
        instance = Boot('runTest')
        instance.setUp()
    return instance


def click(lua, name):
    lua.runlua(
        "for _,c in ipairs(controls) do if c.psgName=='%s' then c:OnClick() end end" % name)


def visible(lua):
    text = lua.runlua(VISIBLE) or ''
    rows = []
    for line in text.splitlines():
        if not line.strip():
            continue
        name, left, right, top, bottom = line.split('|')
        rows.append((name, int(left), int(right), int(top), int(bottom)))
    return rows


def overlaps(rows):
    """Every pair of visible controls that share a pixel."""
    bad = []
    for index, first in enumerate(rows):
        for second in rows[index + 1:]:
            if (first[1] < second[2] and second[1] < first[2]
                    and first[3] < second[4] and second[3] < first[4]):
                bad.append((first[0], second[0]))
    return bad


class NoTwoControlsShareAPlace(unittest.TestCase):
    def setUp(self):
        self.ui = boot(NEWEST)

    def test_every_page_tab_is_clean(self):
        for tab in TABS:
            click(self.ui, tab)
            rows = visible(self.ui)
            self.assertGreater(len(rows), 5, 'the page is drawn: %s' % tab)
            self.assertEqual([], overlaps(rows), 'overlaps on the page %s' % tab)

    def test_every_trajectory_sub_tab_is_clean(self):
        click(self.ui, 'trajectory')
        for sub in SUBTABS:
            click(self.ui, 'trajectory_sub_' + sub)
            rows = visible(self.ui)
            self.assertGreater(len(rows), 5, 'the sub-tab is drawn: %s' % sub)
            self.assertEqual([], overlaps(rows), 'overlaps on the sub-tab %s' % sub)

    def test_the_picker_cells_belong_to_the_picker(self):
        click(self.ui, 'trajectory')
        for sub in ('points', 'groups', 'zone'):
            click(self.ui, 'trajectory_sub_' + sub)
            names = [row[0] for row in visible(self.ui)]
            for name in names:
                self.assertNotIn('experimental_pick_', name,
                                 '%s must not show the picker on %s' % (name, sub))
                self.assertNotIn('experimental_squad_', name,
                                 '%s must not show the squads on %s' % (name, sub))


class ThePileWouldBeCaught(unittest.TestCase):
    """v169 is the build the player photographed; the guard has to fail on it."""

    def setUp(self):
        self.ui = boot(BEFORE)
        click(self.ui, 'trajectory')

    def test_v169_piles_the_point_row(self):
        click(self.ui, 'trajectory_sub_points')
        self.assertNotEqual([], overlaps(visible(self.ui)))

    def test_v169_piles_the_zone_rows(self):
        click(self.ui, 'trajectory_sub_zone')
        self.assertGreaterEqual(len(overlaps(visible(self.ui))), 10)


if __name__ == '__main__':
    unittest.main()
