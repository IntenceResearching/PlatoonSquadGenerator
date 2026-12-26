"""v138: what the player reads on hover.

Rules checked here:

* every control that asks for a hover has a body AND a title in both languages;
* a hover never explains something the player is not looking at (the old blanket
  hover on every text label explained the squad counter on every caption);
* no player-facing string names a mod version, a release number or a log marker
  -- that is documentation, and the owner asked for tips about the game, not
  about our history;
* the two army-wide switches, "Influence" and "Control", say what each of them
  decides and name each other, so they cannot be mistaken for one switch;
* Russian and English stay in step: same placeholders, no Cyrillic in English.

The texts are read straight out of `localization.lua`, so this covers the file
that ships in the archive, not a copy.
"""
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD138 = ROOT / 'experiments/rally-138/PlatoonSquadGenerator'
CYRILLIC = re.compile('[А-Яа-яЁё]')
VERSION = re.compile(r'\bv\d{2,4}\b')
LOG_MARKER = re.compile(r'\b(?:game_\d+|PR #?\d+)\b')


import test_playtest_integration as integration

_TEXTS = {}


def texts(case):
    if not _TEXTS:
        lua = LuaRuntime()
        table = lua.execute((MOD138 / 'lua/localization.lua').read_text(encoding='utf-8'))
        _TEXTS['ru'] = table['ru']
        _TEXTS['en'] = table['en']
        _TEXTS['ui'] = (MOD138 / 'lua/ui.lua').read_text(encoding='utf-8')
    case.ru, case.en, case.ui = _TEXTS['ru'], _TEXTS['en'], _TEXTS['ui']


class Localization(unittest.TestCase):
    def setUp(self):
        texts(self)

    def hovered(self):
        """Controls that ask for a hover: (own title needed?, keys)."""
        buttons = set(re.findall(r"Button\(\s*[A-Za-z0-9_.\[\]]+\s*,\s*'([a-zA-Z0-9_]+)'", self.ui))
        # A numeric suffix is added at creation time; the hover key is per tier.
        buttons.discard('tier_')
        buttons.discard('unit_slot_')
        buttons |= {f'tier_{tier}' for tier in ('ALL', 'T1', 'T2', 'T3', 'EXP')}
        lists = set(re.findall(r"List\([^\n]*,\s*'([a-z_]+)'\)", self.ui))
        helps = set(re.findall(r"Help\([^\n]*?,\s*'([a-z_]+)'", self.ui))
        # `unit_slot` is only a hover: the buttons are unit_slot_1 .. N.
        return buttons, (lists | helps) | {'unit_slot'}

    def test_every_hover_has_a_body_in_both_languages(self):
        buttons, untitled = self.hovered()
        missing = []
        for key in sorted(buttons):
            if key not in self.ru or key not in self.en:
                missing.append(f'{key}: no title')
        for key in sorted(buttons):
            if f'tip_{key}' not in self.ru or f'tip_{key}' not in self.en:
                missing.append(f'{key}: no hover body')
        for key in sorted(untitled):
            if f'tip_{key}' not in self.ru or f'tip_{key}' not in self.en:
                missing.append(f'{key}: no hover body (list/row)')
        self.assertEqual(missing, [])

    def test_the_summary_list_explains_the_counter_it_shows(self):
        """`N/M (ready K)` is what the summary prints; the hover must say so."""
        self.assertIn("'summary'", self.ui)
        for dictionary, words in ((self.ru, ('N/M', 'готово')), (self.en, ('N/M', 'ready'))):
            body = dictionary['tip_summary']
            for word in words:
                self.assertIn(word, body, word)

    def test_plain_labels_do_not_carry_a_hover(self):
        body = re.search(r'local function Text\(parent,text,x,y,size\)(.*?)\n    end', self.ui, re.S)
        self.assertIsNotNone(body)
        self.assertNotIn('Help(', body.group(1), 'a caption is not a control')
        self.assertNotIn('HandleEvent', body.group(1))

    def test_no_player_text_names_a_version_or_one_of_our_playtests(self):
        offenders = []
        for key in self.ru.keys():
            for language, dictionary in (('ru', self.ru), ('en', self.en)):
                text = str(dictionary[key])
                if VERSION.search(text) or LOG_MARKER.search(text):
                    offenders.append(f'{language}.{key}: {text[:70]}')
        self.assertEqual(offenders, [])

    def test_languages_agree_on_placeholders_and_stay_pure(self):
        problems = []
        for key in self.ru.keys():
            ru, en = str(self.ru[key]), str(self.en[key])
            if re.findall(r'%[0-9.]*[sdf]', ru) != re.findall(r'%[0-9.]*[sdf]', en):
                problems.append(f'{key}: placeholders differ')
            if CYRILLIC.search(en):
                problems.append(f'{key}: Cyrillic in English')
            if not en.strip() or not ru.strip():
                problems.append(f'{key}: empty')
        self.assertEqual(problems, [])

    def test_keys_match_between_languages(self):
        self.assertEqual(sorted(self.ru.keys()), sorted(self.en.keys()))


class SwitchTests(unittest.TestCase):
    """The two army-wide switches must not read like one another."""

    def setUp(self):
        texts(self)

    def test_control_and_influence_name_each_other(self):
        self.assertIn('влияни', self.ru['tip_control_toggle'].lower())
        self.assertIn('контрол', self.ru['tip_influence_toggle'].lower())
        self.assertIn('influence', self.en['tip_control_toggle'].lower())
        self.assertIn('control', self.en['tip_influence_toggle'].lower())

    def test_they_describe_different_decisions(self):
        ru_control, ru_influence = self.ru['tip_control_toggle'], self.ru['tip_influence_toggle']
        self.assertNotEqual(ru_control, ru_influence)
        # Control decides a tracked unit and its queue; influence decides what
        # the mod may order and claim, and its red stage appends deficits.
        self.assertIn('очередь', ru_control)
        self.assertIn('дописывает', ru_influence)
        self.assertIn('reserves', self.en['tip_influence_toggle'])
        self.assertIn('adopted again', self.en['tip_control_toggle'])

    def test_every_tier_button_has_its_own_hint(self):
        tips = {}
        for tier in ('ALL', 'T1', 'T2', 'T3', 'EXP'):
            key = f'tip_tier_{tier}'
            self.assertIn(key, self.ru)
            tips[tier] = self.ru[key]
            if tier == 'ALL':
                self.assertIn('все', tips[tier].lower(), key)
            else:
                self.assertIn(tier, tips[tier], key)
        self.assertEqual(len(set(tips.values())), len(tips), 'the same sentence for every tier')
        self.assertNotIn('Все', tips['T1'])

    def test_the_move_retry_switch_is_not_advertised_as_a_beta(self):
        for dictionary in (self.ru, self.en):
            for key in ('tip_idle_retry_toggle', 'tip_run_move'):
                text = str(dictionary[key]).lower()
                self.assertNotIn('эксперимент', text)
                self.assertNotIn('experimental', text)


HOVER_SCAN = r"""
-- Walk every control the panel built, enter it with the mouse and read the
-- hover it created. Maui is mocked, so this is the only way to see what a
-- player would get: a missing body shows up as the raw key ('tip_unit_slot_7'),
-- a missing control shows up as no hover at all.
local bad,n,names={},0,{}
local function scan(tag)
  for _,c in ipairs(controls) do
    if c.HandleEvent and c.psgHelpKey then
      n=n+1
      names[c.psgHelpKey]=true
      tooltip=false
      c:HandleEvent({Type='MouseEnter'})
      local t=tooltip; tooltip=false
      local k=tostring(c.psgHelpKey)
      if not t then bad[#bad+1]=tag..' no hover on '..k
      else
        local body=t.data.body or ''
        if string.sub(body,1,4)=='tip_' then bad[#bad+1]=tag..' raw key '..k..' -> '..body end
        if body=='' then bad[#bad+1]=tag..' empty body '..k end
        if (t.data.text or '')=='' then bad[#bad+1]=tag..' empty title '..k end
      end
    elseif c.HandleEvent and c.OnClick then
      tooltip=false
      c:HandleEvent({Type='MouseEnter'})
      local t=tooltip; tooltip=false
      if not t then bad[#bad+1]=tag..' clickable without hover: '..tostring(c.psgName or (c.label and c.label.text)) end
    end
  end
end
local snap={id=1,entityId=10,revision=3,state='running',production={enabled=true},
  influenceMode='yellow',influenceRevision=2,controlOn=true,controlRevision=1,
  plans={},items={},route={},catalogue={'tank','commander','bot'},cycleList=true}
Update({army=1,groups={{id=1,rootEntityId=10,status='running',factories={}}},snapshot=snap})
scan('start')
local function tab(k) local b=buttons[localization.Text(k,nil,'ru')]; if b then b:OnClick() else bad[#bad+1]='no tab '..k end end
tab('overview'); scan('overview')
tab('squads'); scan('squads')
local add=buttons[localization.Text('add_plan',nil,'ru')]
if add then add:OnClick(); scan('squads+card') else bad[#bad+1]='no add_plan' end
local imp=buttons[localization.Text('import_template',nil,'ru')]
if imp then imp:OnClick(); scan('templates') else bad[#bad+1]='no import_template' end
tab('groups'); scan('groups')
local list={}
for k in pairs(names) do list[#list+1]=k end
table.sort(list)
return {bad=bad,n=n,keys=list}
"""


class HoverCoverageTests(unittest.TestCase):
    """Every control the player can point at has a hover that says something."""

    runlua = integration.PlaytestUITests.runlua

    def setUp(self):
        with patch.object(integration, 'MOD', MOD138):
            integration.PlaytestUITests.setUp(self)

    def test_no_control_shows_a_placeholder_or_nothing(self):
        result = self.runlua(HOVER_SCAN)
        problems = list(result['bad'].values())
        self.assertEqual(problems, [], '\n'.join(problems))

    def test_the_panel_is_wide_enough_for_this_to_mean_something(self):
        result = self.runlua(HOVER_SCAN)
        self.assertGreaterEqual(result['n'], 300, 'the panel did not render')
        keys = set(result['keys'].values())
        for key in ('control_toggle', 'influence_toggle', 'unit_slot', 'tier_T1',
                    'plan_card', 'factory_list', 'row_assign', 'summary'):
            self.assertIn(key, keys, key)


if __name__ == '__main__':
    unittest.main()
