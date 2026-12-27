"""v170: раскладка «Выбора» та же, что в v167 — по эскизу владельца.

Эскиз (прислан 2026-12-27) задаёт страницу сверху вниз: широкая полоса селектора,
три блока экспериментов, две широкие ячейки отрядов, три узкие ячейки кандидатов и
широкая полоса внизу. В v155–v166 всё это лежало иначе: три блока сверху, сетка 2×2
из четырёх ячеек, список на две строки внизу. Владелец: «селектор под экспы и отряды
не соотв моему эскизу».

Тест держит две вещи: раскладка из `ui.lua` читается чекером и не содержит наложений,
а последовательность полос в коде — та, что на рисунке (`docs/evidence/version-167-pick.png`
рисует её из тех же координат).
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

import check_ui_layout as layout  # noqa: E402

NEWEST = ROOT / 'experiments/rally-170/PlatoonSquadGenerator'
OLD = ROOT / 'experiments/rally-165/PlatoonSquadGenerator'
UI = NEWEST / 'lua/ui.lua'


def trajectory_controls():
    source = UI.read_text(encoding='utf-8')
    block = dict(layout.page_blocks(source))['trajectory']
    return layout.apply_widths(layout.rects(block), block)


class PickerFollowsTheDrawing(unittest.TestCase):
    def setUp(self):
        self.controls = {c['name']: c for c in trajectory_controls()}

    def test_selector_strip_is_on_top_and_wide(self):
        strip = self.controls['trajectoryPickStrip']
        self.assertEqual((strip['x'], strip['y'], strip['w']), (4.0, 158.0, 336.0))
        self.assertLessEqual(strip['y'] + strip['h'], 212, 'the blocks go under the strip')

    def test_three_blocks_of_experimentals(self):
        blocks = [self.controls['experimental_pick_#%d' % i] for i in (1, 2, 3)]
        self.assertEqual([b['y'] for b in blocks], [212.0, 212.0, 212.0])
        self.assertEqual([b['x'] for b in blocks], [4.0, 116.0, 228.0])
        self.assertEqual([b['w'] for b in blocks], [108.0, 108.0, 108.0])

    def test_two_wide_squad_cells_then_three_narrow(self):
        wide = [self.controls['experimental_squad_#%d' % i] for i in (1, 2)]
        narrow = [self.controls['experimental_squad_#%d' % i] for i in (3, 4, 5)]
        self.assertEqual([(c['y'], c['w']) for c in wide], [(254.0, 164.0), (254.0, 164.0)])
        self.assertEqual([c['y'] for c in narrow], [302.0, 302.0, 302.0])
        self.assertEqual([c['w'] for c in narrow], [108.0, 108.0, 108.0])

    def test_bands_do_not_overlap_and_stay_on_the_page(self):
        problems = layout.check(UI)
        self.assertEqual(problems, [])
        for control in trajectory_controls():
            self.assertLessEqual(control['x'] + control['w'], 344, control['name'])
            self.assertLessEqual(control['y'] + control['h'], 350, control['name'])


class SourceSaysTheSame(unittest.TestCase):
    def setUp(self):
        self.ui = UI.read_text(encoding='utf-8')
        self.runtime = (NEWEST / 'lua/runtime.lua').read_text(encoding='utf-8')

    def test_five_cells_not_four(self):
        self.assertIn('for index=1,5 do', self.ui)
        self.assertNotIn('for index=1,4 do', self.ui)

    def test_the_sim_offers_three_spares(self):
        self.assertIn('if table.getn(spare)>=3 then break end', self.runtime)

    def test_the_picker_band_is_a_sub_tab_row(self):
        """v170: the strip and the six cells of the picker hide together."""
        self.assertIn('local pickControls={S.trajectoryPickStrip}', self.ui)
        self.assertIn('pick=pickControls,', self.ui)
        self.assertIn("SubVisible(subGroups.pick,S.trajectorySub=='pick')", self.ui)

    def test_the_old_two_line_list_is_gone(self):
        self.assertNotIn('trajectoryPickList', self.ui)

    def test_the_wireframe_exists(self):
        self.assertTrue((ROOT / 'docs/evidence/version-167-pick.png').exists())


class TheOldLayoutIsStillCaught(unittest.TestCase):
    def test_v165_reported(self):
        self.assertGreater(len(layout.check(OLD / 'lua/ui.lua')), 5)


if __name__ == '__main__':
    unittest.main()
