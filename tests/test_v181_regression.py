"""Run the inherited regression chain against the v181 overlay -- really.

The chain from v160 on was built as ``OnVNNN(previous.load_tests(...))``.
``unittest.TestSuite.__init__`` *iterates* the suite it is given and adds its
children one by one, so every inner wrapper (``OnV179``, ``OnV178``, ...,
``OnV159``) was dropped and only the outermost ``run`` executed.  The outermost
``run`` patched one module constant that nobody read any more; the inherited
sets therefore ran against the overlay they were written for (v136, v155,
v159, ...), not against the new one.  v181 found this when a v181 rule change
broke no inherited test at all.

Here the chain is nested on purpose: every ``OnVNNN`` wrapper of v160..v180 is
rebuilt as a suite with one child, so each ``run`` is active and each level's
``MODNNN`` redirect reaches the next.  The overlay the inherited sets see is
``experiments/rally-181``; ``WrappersAreNested`` proves it from inside a test.

Run that way, the chain shows two kinds of inherited expectation that the
current panel and rules no longer meet.  Both are listed here by name, with the
test that holds the current rule, instead of being hidden:

* rules v181 changes on purpose (owner decisions of 2026-12-30): a cancelled
  build is ordered again; a helper whose Assist merely fell off is sent back;
  two groups may share a rally cell; a factory that drops orders is asked again
  after a pause instead of for ever;
* panel layout checks of v143..v155 that read the source text of the pre-v172
  panel (four tabs, sub-tabs under "Trajectory", the old scan function): the
  five-tab panel of v172 and its render tests replaced them.

Everything else in the chain must pass against v181.
"""

import contextlib
import importlib
import unittest
from unittest.mock import patch

import fa_lua
import test_v159_regression as v159
import test_v180_regression as v180

ROOT = v159.ROOT
MOD181 = ROOT / 'experiments/rally-181/PlatoonSquadGenerator'

# The wrapper classes of the chain, innermost first.  v174 was never released.
CHAIN_VERSIONS = [v for v in range(160, 181) if v != 174]

# Inherited cases whose expectation is replaced on purpose:
# (module, class, test) -> the test that holds the current rule.
REPLACED = {
    # --- v181 rule changes --------------------------------------------------------
    ('test_v127_grid', 'RallyTests', 'test_neighbouring_groups_with_one_rally_do_not_share_cells'):
        'v181: groups with one rally share cells (test_v181_audit.SharedRallyCellsTests)',
    ('test_v127_production', 'QueueSettlementTests', 'test_factory_that_never_starts_is_asked_a_bounded_number_of_times'):
        'v181: after three dropped requests the factory is asked again every 300 ticks (test_v181_audit.DroppedRequestsTests)',
    ('test_v131_succession', 'HelperTests', 'test_the_players_order_takes_the_helper_out_for_good'):
        'v181: a helper whose Assist fell off without other work is sent back (test_v181_audit.HelperReassistTests)',
    ('test_v131_succession', 'HelperTests', 'test_a_helper_added_by_hand_leaves_the_same_way'):
        'v181: same rule for a helper added by hand (test_v181_audit.HelperReassistTests)',
    ('test_v131_succession', 'HelperTests', 'test_a_stopped_helper_is_not_ordered_again'):
        'v181: a stopped helper without other work is ordered again, three times (test_v181_audit.HelperReassistTests)',
    ('test_v131_succession', 'HelperTests', 'test_a_unit_on_the_pad_of_a_factory_that_left_the_group_and_died'):
        'v181: the helper does not leave on a bare guard loss (test_v181_audit.HelperReassistTests)',
    ('test_v131_succession', 'UpgradeTests', 'test_order_before_during_and_after_the_upgrade'):
        'v181: the first leg takes the helper away with a bare guard loss (test_v181_audit.HelperReassistTests.test_an_upgrading_helper_is_not_reassisted)',
    # --- pre-v172 panel layout, read from the source text ---------------------------
    ('test_v143_trajectory_ui', 'TrajectoryTabTests', 'test_the_panel_has_four_tabs_and_the_new_one_opens'):
        'v172: five tabs (test_v172_panel, test_v181_render)',
    ('test_v143_trajectory_ui', 'TrajectoryTabTests', 'test_the_page_offers_every_action_the_model_has'):
        'v172: trajectory_prev/next became the row list (test_v172_panel, test_v181_render)',
    ('test_v143_trajectory_ui', 'TrajectoryTabTests', 'test_every_control_on_the_page_has_a_hover_that_says_something'):
        'v172: the page is laid out differently; hover coverage is test_v138_text.HoverCoverageTests on the current panel',
    ('test_v150_experimental_registry', 'RuntimeAndPanelTests', 'test_the_scan_is_bounded_and_own_army_only'):
        'v160: the area scan replaced IsExperimental in ScanExperimentals (test_v160_area_scan)',
    ('test_v153_experimental_field', 'PanelSourceTests', 'test_the_page_has_three_sub_tabs'):
        'v172: the experimental page has its own tab (test_v172_panel)',
    ('test_v153_experimental_field', 'PanelSourceTests', 'test_the_zone_controls_are_on_the_page'):
        'v172: zone controls moved to the experimental tab (test_v172_panel, test_v181_render)',
    ('test_v153_experimental_field', 'PanelSourceTests', 'test_the_zone_centre_is_placed_by_a_click'):
        'v172: the zone is drawn by a drag, not armed by a click (test_v172_panel)',
    ('test_v153_experimental_field', 'PanelSourceTests', 'test_the_counter_stands_next_to_the_experimentals'):
        'v172: the counter is part of the experimental tab (test_v172_panel)',
    ('test_v153_experimental_field', 'MapTests', 'test_the_panel_passes_the_zone_to_the_map'):
        'v172: the map call changed shape (test_v172_panel, test_v176_audit)',
    ('test_v153_experimental_field', 'MapTests', 'test_the_shape_comes_from_the_snapshot'):
        'v172: map_markers reads the zone differently (test_v172_panel, test_v176_audit)',
    ('test_v154_merge', 'PanelTests', 'test_the_page_has_room_for_the_new_row'):
        'v172: page sizes changed with the five-tab layout (test_v170_render, test_v181_render)',
    ('test_v155_pick', 'PanelTests', 'test_the_fourth_sub_tab_is_there_and_does_not_steal_the_tab_width'):
        'v172: the pick page is a sub-tab of the experimental tab (test_v172_panel)',
    ('test_v155_pick', 'PanelTests', 'test_the_three_areas_are_there'):
        'v172: the pick page controls were renamed (test_v172_panel)',
    ('test_v155_pick', 'PanelRenderTests', 'test_the_page_opens_and_fills_its_blocks'):
        'v172: the pick page is rendered by test_v172_panel / test_v181_render',
    ('test_v155_pick', 'PanelRenderTests', 'test_an_empty_snapshot_leaves_the_blocks_out'):
        'v172: the pick page is rendered by test_v172_panel / test_v181_render',
}

COMPOSITION_ALIAS = '''
  -- The harness loaded composition.lua under the overlay's own name; the v136
  -- tiers set reads PSGComposition136.  (The v159 alias list stops at 159.)
  local c=rawget(_G,'PSGComposition181')
  assert(type(c)=='table','PSGComposition181 is not loaded')
  PSGComposition136=c
'''


class OnV181(unittest.TestSuite):
    """The nested chain, with the v180 reference redirected to v181."""

    def run(self, result, debug=False):
        def composition_setup(case):
            super(v159.CompositionOnV159, case).setUp()
            case.runlua(COMPOSITION_ALIAS)

        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(v180, 'MOD180', MOD181))
            stack.enter_context(patch.object(v159.CompositionOnV159, 'setUp', composition_setup))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


def replaced(test):
    name = test._testMethodName
    for cls in type(test).__mro__:
        reason = REPLACED.get((cls.__module__, cls.__name__, name))
        if reason and name in vars(cls):
            return reason
    return None


class Replaced(unittest.TestCase):
    """A placeholder that records why an inherited case is not run on v181.

    The loader must not collect it as a test of this module (load_tests builds
    the suite), hence the constructor is only usable with an original case.
    """

    def __init__(self, original=None, reason=None):
        super().__init__('test_replaced')
        self.original = original
        self.reason = reason

    def id(self):
        return (self.original.id() if self.original else super().id()) + ' [replaced on v181]'

    def test_replaced(self):
        self.skipTest(self.reason or 'placeholder')


def without_replaced(suite):
    """The same suite tree (every wrapper class kept), replaced cases swapped out."""
    children = []
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            children.append(without_replaced(test))
        else:
            reason = replaced(test)
            children.append(Replaced(test, reason) if reason else test)
    return type(suite)([*children])


def nested_chain(loader, tests, pattern):
    """OnV159(...) wrapped by OnV160 ... OnV180, each as the single child of the next."""
    suite = v159.load_tests(loader, tests, pattern)
    for version in CHAIN_VERSIONS:
        module = importlib.import_module(f'test_v{version}_regression')
        wrapper = getattr(module, f'OnV{version}')
        suite = wrapper([suite])
    return suite


class WrappersAreNested(unittest.TestCase):
    """Proof from inside the chain that every wrapper's run() is active."""

    def test_every_level_of_the_chain_points_at_v181(self):
        import test_v136_regression as v136
        import test_v155_pick as pick
        import test_v131_succession as succession
        import v127_fixture as v127
        self.assertEqual(v136.MOD136, MOD181, 'OnV159.run did not patch the v136 chain pin')
        self.assertEqual(pick.MOD, MOD181, 'OnV159.run did not patch the v155 pin')
        self.assertEqual(v159.MOD159, MOD181)
        for version in CHAIN_VERSIONS:
            module = importlib.import_module(f'test_v{version}_regression')
            self.assertEqual(getattr(module, f'MOD{version}'), MOD181, f'OnV{version}.run inactive')
        # The v131 world is re-pointed per case (test_v136_regression.on_v136 reads
        # MOD136 at run time), so a v131 case booted here sees the v181 overlay.
        case = v136.on_v136(succession.HelperTests)('test_a_lost_helper_comes_back_to_its_place')
        seen = {}

        def record(self_, _seen=seen):
            _seen['boot'] = succession.boot.__defaults__
            _seen['v127'] = v127.MOD127
        with patch.object(succession.HelperTests, 'test_a_lost_helper_comes_back_to_its_place', record), \
                patch.object(succession.Base, 'setUp', lambda self_: None), \
                patch.object(succession.Base, 'tearDown', lambda self_: None):
            case.run(unittest.TestResult())
        self.assertEqual(seen, {'boot': (MOD181,), 'v127': MOD181})

    def test_the_runtime_bound_by_the_chain_modules_is_the_engine_one(self):
        import test_playtest_runtime as fixture
        self.assertIs(fixture.LuaRuntime, fa_lua.FaLuaRuntime)


class ReplacedCasesStillExist(unittest.TestCase):
    """The replaced names still exist upstream: a renamed case must not vanish silently."""

    def test_every_replaced_case_is_found_in_its_module(self):
        for module_name, case_name, test_name in REPLACED:
            module = importlib.import_module(module_name)
            case = getattr(module, case_name)
            self.assertIn(test_name, vars(case), f'{module_name}.{case_name}.{test_name} is gone')

    def test_every_replaced_case_is_in_the_chain(self):
        loader = unittest.TestLoader()
        found = set()

        def walk(suite):
            for test in suite:
                if isinstance(test, unittest.TestSuite):
                    walk(test)
                elif isinstance(test, Replaced):
                    found.add(test.reason)
        walk(without_replaced(nested_chain(loader, None, None)))
        self.assertEqual(found, set(REPLACED.values()))


def load_tests(loader, tests, pattern):
    # The chain is run first, under the nested wrappers and inside the
    # v136-regression wrapper the WrappersAreNested proof must be a part of.
    chain = nested_chain(loader, tests, pattern)
    chain = without_replaced(chain)
    inner = chain
    while True:
        children = list(inner)
        suites = [child for child in children if isinstance(child, unittest.TestSuite)]
        if len(children) == 1 and suites:
            inner = suites[0]
        else:
            break
    inner.addTests(loader.loadTestsFromTestCase(WrappersAreNested))
    suite = unittest.TestSuite([chain])
    suite.addTests(loader.loadTestsFromTestCase(ReplacedCasesStillExist))
    return OnV181([suite])


if __name__ == '__main__':
    unittest.main()
