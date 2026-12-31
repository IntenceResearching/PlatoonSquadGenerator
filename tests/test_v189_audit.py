"""Source and sim checks for the v189 candidate: the same files and the same units on every client.

v189 answers the desync review (REPORT.md §4.1 and §4.5; PROMPT-CODE-CHANGES.md
Z0, Z8, Z9) in the overlay -- ``mods/current`` (v82) stays frozen:

1. the overlay identity (uid/version 189, the composition alias);
2. what differs from v188: the fourteen places that look the mod up in
   ``__active_mods`` now take the newest copy by the number in its uid and no
   longer ``break`` at the first match (``runtime.lua`` 8, ``service.lua`` 2,
   ``ui.lua`` 1, ``hook/lua/SimCallbacks.lua`` 1, ``hook/lua/UserSync.lua`` 1
   -- new in the overlay -- ``hook/lua/ui/game/gamemain.lua`` 1); two copies
   are named once per environment in a WARN;
3. the sim no longer lets the engine's list order choose units:
   ``AdoptPresentUnits`` adopts by EntityId, ``pickupTarget`` breaks an equal
   distance by EntityId; the places where the order was already harmless carry
   the ``[DESYNC-FIX Z8]``/``[DESYNC-FIX Z9]`` invariant comments;
4. the engine's limits: the upvalue scan, Lua 5.0 compiles every changed file.

The T9 cases run the real resolver blocks and the real sim methods under lupa
with the engine's list reversed: the result must not move.  These remain
mock/source checks: nothing of this has yet been seen in a FAF game.
"""

import filecmp
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))

import fa_lua  # noqa: E402
import test_playtest_runtime as fixture  # noqa: E402
import test_v181_audit as audit  # noqa: E402

MOD189 = ROOT / 'experiments/rally-189/PlatoonSquadGenerator'
MOD188 = ROOT / 'experiments/rally-188/PlatoonSquadGenerator'
BASE = ROOT / 'mods/current/PlatoonSquadGenerator'
LUA50 = os.environ.get('LUA50')

RESOLVER_FILES = {
    'lua/runtime.lua': 8,
    'lua/service.lua': 2,
    'lua/ui.lua': 1,
    'hook/lua/SimCallbacks.lua': 1,
    'hook/lua/UserSync.lua': 1,
    'hook/lua/ui/game/gamemain.lua': 1,
}
CHANGED = ['README.md', 'hook/lua/SimCallbacks.lua', 'hook/lua/ui/game/gamemain.lua',
           'lua/composition.lua', 'lua/runtime.lua', 'lua/service.lua',
           'lua/succession.lua', 'lua/ui.lua', 'mod_info.lua']
RESOLVER = re.compile(
    r"local mod,bestVersion,copies=nil,-1,0\n"
    r"(?P<indent>[ ]*)for _,candidate in pairs\(__active_mods or \{\}\) do\n"
    r".*?\n(?P=indent)end\n", re.S)
WARN_LINE = ("WARN('[PSG_PLAYTEST] ' .. copies .. ' copies of the mod are enabled; using ' .. tostring(mod.uid)"
             " .. ' v' .. bestVersion .. ' - remove the old mod folder')")


def read(mod, name):
    return (mod / name).read_text(encoding='utf-8')


def resolver_blocks(name):
    return [match.group(0) for match in RESOLVER.finditer(read(MOD189, name))]


def code_lines(source):
    """The source without its ``--`` comment lines (the mods use no block comments)."""
    return '\n'.join(line for line in source.splitlines() if not line.strip().startswith('--'))


# ---------------------------------------------------------------------------
# 1-2. identity and the diff against v188
# ---------------------------------------------------------------------------

class IdentityTests(unittest.TestCase):
    def test_the_overlay_is_v189(self):
        info = read(MOD189, 'mod_info.lua')
        self.assertIn('uid = "platoon_squad_generator_189"', info)
        self.assertIn('version = 189', info)
        self.assertIn("rawget(_G,'PSGComposition189')", read(MOD189, 'lua/runtime.lua'))
        self.assertNotIn('PSGComposition188', read(MOD189, 'lua/runtime.lua'))

    def test_what_differs_from_v188(self):
        changed, new = [], []
        for path in sorted(MOD189.rglob('*')):
            if path.is_file():
                other = MOD188 / path.relative_to(MOD189)
                if not other.exists():
                    new.append(str(path.relative_to(MOD189)))
                elif not filecmp.cmp(path, other, shallow=False):
                    changed.append(str(path.relative_to(MOD189)))
        self.assertEqual(changed, CHANGED)
        self.assertEqual(new, ['hook/lua/UserSync.lua'])
        for path in sorted(MOD188.rglob('*')):
            if path.is_file():
                self.assertTrue((MOD189 / path.relative_to(MOD188)).exists(), f'{path} is gone from v189')

    def test_the_card_did_not_change_except_the_identity(self):
        self.assertEqual(read(MOD188, 'mod_info.lua').replace('188', '189'), read(MOD189, 'mod_info.lua'))

    def test_the_user_sync_hook_is_the_v82_one_with_the_resolver(self):
        """The hook joins the overlay for the resolver alone; everything after it is the baseline."""
        before = read(BASE, 'hook/lua/UserSync.lua')
        after = read(MOD189, 'hook/lua/UserSync.lua')
        self.assertEqual(before[before.index('    local previous=OnSync'):],
                         after[after.index('    local previous=OnSync'):])
        self.assertIn("string.find(mod.uid,'^platoon_squad_generator_%d+$') then location=mod.location; break end", before)
        self.assertNotIn('break', code_lines(after))

    def test_the_manual_names_the_newest_copy_and_no_fix(self):
        readme = read(MOD189, 'README.md')
        self.assertIn('мод у всех игроков берёт самую новую по номеру версии', readme)
        self.assertIn('`copies of the mod are enabled`', readme)
        for banned in ('fix', 'Fix', 'исправлен', 'Исправлен', 'v189', 'v188', 'десинк'):
            self.assertNotIn(banned, readme, banned)
        before = read(MOD188, 'README.md').splitlines()
        after = readme.splitlines()
        self.assertEqual([line for line in before if line not in after],
                         ['2. В папке модов должна остаться **только одна** копия этого мода. Две копии мешают',
                          '   друг другу.',
                          '  прошлой.'])


# ---------------------------------------------------------------------------
# 2. Z0: the resolver, in the source
# ---------------------------------------------------------------------------

class ResolverSourceTests(unittest.TestCase):
    def test_every_lookup_is_the_same_block_and_none_breaks(self):
        total = 0
        for name, expected in RESOLVER_FILES.items():
            blocks = resolver_blocks(name)
            self.assertEqual(len(blocks), expected, name)
            source = read(MOD189, name)
            self.assertEqual(source.count('pairs(__active_mods'), expected, name)
            for block in blocks:
                body = code_lines('\n'.join(line.strip() for line in block.splitlines()))
                self.assertNotIn('break', body, name)
                self.assertIn("string.find(candidate.uid,'^platoon_squad_generator_(%d+)$')", body, name)
                self.assertIn('local version=tonumber(digits)', body, name)
                self.assertIn('if version>bestVersion then mod,bestVersion=candidate,version end', body, name)
                self.assertIn('copies=copies+1', body, name)
            self.assertEqual(source.count('[DESYNC-FIX Z0]'), expected, name)
            total += expected
        self.assertEqual(total, 14)
        for name in ('lua/runtime.lua', 'lua/service.lua', 'lua/ui.lua', 'hook/lua/SimCallbacks.lua',
                     'hook/lua/UserSync.lua', 'hook/lua/ui/game/gamemain.lua'):
            self.assertNotIn("'^platoon_squad_generator_%d+$'", read(MOD189, name), name)

    def test_the_warning_is_written_once_per_environment_in_the_sim_and_the_ui(self):
        for name in ('hook/lua/SimCallbacks.lua', 'hook/lua/ui/game/gamemain.lua'):
            source = read(MOD189, name)
            self.assertEqual(source.count(WARN_LINE), 1, name)
            self.assertIn("rawget(_G,'PSGDesyncFixZ0Warned')==nil", source, name)
            self.assertIn("rawset(_G,'PSGDesyncFixZ0Warned',true)", source, name)
        for name in ('lua/runtime.lua', 'lua/service.lua', 'lua/ui.lua', 'hook/lua/UserSync.lua'):
            self.assertNotIn('copies of the mod are enabled', read(MOD189, name), name)

    def test_the_rest_of_each_lookup_is_the_v188_text(self):
        """Only the loop changed: what each place does with the mod it found is the old text, re-indented."""
        old_loop = {"for _,mod in pairs(__active_mods or {}) do",
                    "if type(mod)=='table' and type(mod.uid)=='string'",
                    "and string.find(mod.uid,'^platoon_squad_generator_%d+$') then",
                    'break', 'location=mod.location; break'}
        z8 = {"local COMPOSITION=rawget(_G,'PSGComposition188')",
              "assemblyLog(g,'bind_adopted','unit='..(idOk and tostring(id) or '?')..' bp='..tostring(bp))",
              'local best,bestDistance',
              'if (not wantedKind or wantedKind==kind) and distance<=radius*radius',
              'and (bestDistance==nil or distance<bestDistance) then',
              'best,bestDistance=unit,distance'}
        for name, extra in (('lua/runtime.lua', z8), ('lua/service.lua', set()), ('lua/ui.lua', set())):
            before = read(MOD188, name).splitlines()
            after = read(MOD189, name).splitlines()
            kept = {line.strip() for line in after}
            removed = {line.strip() for line in before if line not in after}
            self.assertEqual(removed - old_loop - kept, extra, name)
            self.assertTrue(old_loop <= removed | {'location=mod.location; break'}, name)


# ---------------------------------------------------------------------------
# 2. Z0: the resolver, running (T9: the list reversed)
# ---------------------------------------------------------------------------

def fresh_lua():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute('''
      warns={}; logs={}; imports={}
      function WARN(s) warns[table.getn(warns)+1]=tostring(s) end
      function LOG(s) logs[table.getn(logs)+1]=tostring(s) end
      function import(path) imports[table.getn(imports)+1]=path; error('stop at '..path,0) end
      function table.getn(t) return #t end
    ''')
    return lua


OLD = "{uid='platoon_squad_generator_188',version=188,name='Platoon Squad Generator',location='/old'}"
NEW = "{uid='platoon_squad_generator_189',version=189,name='Platoon Squad Generator',location='/new'}"
STRANGER = "{uid='platoon_squad_generatorx_999',location='/stranger'}"
LONGER = "{uid='platoon_squad_generator_extra_999',location='/longer'}"
WORDS = "{uid='platoon_squad_generator_new',location='/words'}"
NOISE = "{uid=42,location='/noise'}, 'text', false"


class ResolverRunTests(unittest.TestCase):
    """Each of the twelve blocks, as written, with the engine's list in both orders."""

    def resolve(self, block, mods):
        lua = fresh_lua()
        lua.execute('__active_mods={' + mods + '}')
        body = '\n'.join(line.strip() for line in block.splitlines())
        return lua.execute(body + '\nreturn mod and mod.uid, bestVersion, copies')

    def test_every_block_takes_the_newest_copy_whichever_comes_first(self):
        for name in RESOLVER_FILES:
            for block in resolver_blocks(name):
                for mods in (OLD + ',' + NEW, NEW + ',' + OLD,
                             NOISE + ',' + OLD + ',' + STRANGER + ',' + NEW + ',' + LONGER + ',' + WORDS):
                    uid, version, copies = self.resolve(block, mods)
                    self.assertEqual((uid, version, copies), ('platoon_squad_generator_189', 189, 2), (name, mods))

    def test_one_copy_a_stranger_and_nothing(self):
        for name in RESOLVER_FILES:
            for block in resolver_blocks(name):
                self.assertEqual(self.resolve(block, OLD), ('platoon_squad_generator_188', 188, 1), name)
                self.assertEqual(self.resolve(block, STRANGER + ',' + LONGER + ',' + WORDS + ',' + NOISE),
                                 (None, -1, 0), name)
                lua = fresh_lua()
                body = '\n'.join(line.strip() for line in block.splitlines())
                self.assertEqual(lua.execute(body + '\nreturn mod, bestVersion, copies'), (None, -1, 0), name)

    def test_the_version_is_numeric_not_lexical(self):
        """uid 1000 beats uid 999 and uid 200 beats uid 189: digits, not strings."""
        for block in resolver_blocks('hook/lua/SimCallbacks.lua'):
            mods = ("{uid='platoon_squad_generator_999',location='/a'},"
                    "{uid='platoon_squad_generator_1000',location='/b'},"
                    "{uid='platoon_squad_generator_200',location='/c'}")
            self.assertEqual(self.resolve(block, mods), ('platoon_squad_generator_1000', 1000, 3))


class HookRunTests(unittest.TestCase):
    """The three hooks, executed: the import goes to the newest copy, the WARN once."""

    def sim_hook(self, mods, lua=None):
        lua = lua or fresh_lua()
        lua.execute('__active_mods={' + mods + '}')
        lua.execute(read(MOD189, 'hook/lua/SimCallbacks.lua'))
        return lua

    def test_the_sim_hook_imports_from_the_newest_copy_in_both_orders(self):
        for mods in (OLD + ',' + NEW, NEW + ',' + OLD):
            lua = self.sim_hook(mods)
            self.assertEqual(lua.eval('imports[1]'), '/new/lua/chain_diagnostics.lua', mods)
            warns = [lua.eval(f'warns[{i}]') for i in range(1, lua.eval('table.getn(warns)') + 1)]
            copies = [w for w in warns if 'copies of the mod are enabled' in w]
            self.assertEqual(copies, ['[PSG_PLAYTEST] 2 copies of the mod are enabled; using '
                                      'platoon_squad_generator_189 v189 - remove the old mod folder'], mods)

    def test_the_sim_hook_warns_once_per_environment(self):
        lua = self.sim_hook(OLD + ',' + NEW)
        self.sim_hook(NEW + ',' + OLD, lua)
        warns = [lua.eval(f'warns[{i}]') for i in range(1, lua.eval('table.getn(warns)') + 1)]
        self.assertEqual(len([w for w in warns if 'copies of the mod are enabled' in w]), 1)
        self.assertEqual(lua.eval('imports[2]'), '/new/lua/chain_diagnostics.lua')
        self.assertTrue(lua.eval("rawget(_G,'PSGDesyncFixZ0Warned')"))

    def test_one_copy_warns_nothing(self):
        lua = self.sim_hook(NEW)
        warns = [lua.eval(f'warns[{i}]') for i in range(1, lua.eval('table.getn(warns)') + 1)]
        self.assertEqual([w for w in warns if 'copies of the mod' in w], [])
        self.assertEqual(lua.eval('imports[1]'), '/new/lua/chain_diagnostics.lua')
        self.assertIsNone(lua.eval("rawget(_G,'PSGDesyncFixZ0Warned')"))

    def test_the_ui_hook_creates_the_panel_from_the_newest_copy(self):
        for mods in (OLD + ',' + NEW, NEW + ',' + OLD):
            lua = fresh_lua()
            lua.execute('__active_mods={' + mods + '}')
            lua.execute('''
              created={}; gameUIHidden=false
              function CreateUI(isReplay) end
              function HideGameUI(state) end
              function import(path)
                imports[table.getn(imports)+1]=path
                return {Create=function(mod) created[table.getn(created)+1]=mod.uid end,
                        SetGameplayVisible=function(v) end}
              end
            ''')
            lua.execute(read(MOD189, 'hook/lua/ui/game/gamemain.lua'))
            lua.execute('CreateUI(false); HideGameUI("on"); HideGameUI("off")')
            self.assertEqual(lua.eval('created[1]'), 'platoon_squad_generator_189', mods)
            self.assertEqual(lua.eval('imports[1]'), '/new/lua/ui.lua', mods)
            self.assertEqual(lua.eval('imports[3]'), '/new/lua/ui.lua', mods)
            warns = [lua.eval(f'warns[{i}]') for i in range(1, lua.eval('table.getn(warns)') + 1)]
            self.assertEqual(warns, ['[PSG_PLAYTEST] 2 copies of the mod are enabled; using '
                                     'platoon_squad_generator_189 v189 - remove the old mod folder'],
                             'three lookups, one line')

    def test_the_ui_hook_in_a_replay_resolves_nothing_and_warns_nothing(self):
        lua = fresh_lua()
        lua.execute('__active_mods={' + OLD + ',' + NEW + '}')
        lua.execute('function CreateUI(isReplay) end; function HideGameUI(state) end')
        lua.execute(read(MOD189, 'hook/lua/ui/game/gamemain.lua'))
        lua.execute('CreateUI(true)')
        self.assertEqual(lua.eval('table.getn(warns)'), 0)
        self.assertEqual(lua.eval('table.getn(imports)'), 0)

    def test_the_sync_hook_updates_the_panel_of_the_newest_copy(self):
        for mods in (OLD + ',' + NEW, NEW + ',' + OLD):
            lua = fresh_lua()
            lua.execute('__active_mods={' + mods + '}')
            lua.execute('''
              updates={}
              function OnSync() end
              function import(path)
                imports[table.getn(imports)+1]=path
                return {Update=function(data) updates[table.getn(updates)+1]=data end}
              end
              Sync={SquadAssemblyPlaytest={tick=1}}
            ''')
            lua.execute(read(MOD189, 'hook/lua/UserSync.lua'))
            lua.execute('OnSync(); OnSync()')
            self.assertEqual(lua.eval('imports[1]'), '/new/lua/ui.lua', mods)
            self.assertEqual(lua.eval('table.getn(imports)'), 1, 'the module is imported once')
            self.assertEqual(lua.eval('table.getn(updates)'), 2)
            self.assertEqual(lua.eval('table.getn(warns)'), 0, 'the sync hook does not repeat the warning')


# ---------------------------------------------------------------------------
# 3. Z8/Z9: the invariants in the source
# ---------------------------------------------------------------------------

class InvariantSourceTests(unittest.TestCase):
    def test_every_spatial_query_carries_its_lock_or_its_sort(self):
        runtime = read(MOD189, 'lua/runtime.lua')
        self.assertEqual(runtime.count('[DESYNC-FIX Z8]'), 5,
                         'Grid.Boxes, ScanExperimentals, AdoptPresentUnits, EstimateRallyUnits, pickupTarget')
        self.assertEqual(runtime.count('[DESYNC-FIX Z9]'), 2, 'Catalogue, the factories of the snapshot')
        self.assertEqual(read(MOD189, 'lua/succession.lua').count('[DESYNC-FIX Z8]'), 1, 'standingAt')
        self.assertEqual(read(MOD189, 'lua/composition.lua').count('[DESYNC-FIX Z9]'), 1, 'chain')
        # Every GetUnitsInRect call site sits in a function that carries the lock.
        self.assertEqual(code_lines(runtime).count('GetUnitsInRect'), 5)
        self.assertEqual(code_lines(read(MOD189, 'lua/succession.lua')).count('GetUnitsInRect'), 1)
        for anchor in ('function Grid.Boxes(g,x0,z0,x1,z1)', 'function Methods:ScanExperimentals()',
                       'function Methods:AdoptPresentUnits(g, f)', 'local function pickupTarget(army, x, z, wantedKind)'):
            self.assertIn(anchor, runtime, anchor)
        self.assertEqual(runtime.count('GetUnitsInRect(x1,z1,x2,z2)'), 0, 'no plain wrapper hides a call')

    def test_adoption_sorts_by_entity_id_before_any_side_effect(self):
        runtime = read(MOD189, 'lua/runtime.lua')
        body = runtime[runtime.index('function Methods:AdoptPresentUnits(g, f)'):runtime.index('function Methods:UpdateRallyScan(g)')]
        self.assertIn('table.sort(candidates,function(a,b) return a.id<b.id end)', body)
        self.assertLess(body.index('table.sort(candidates'), body.index('quarantineDepartures({u})'))
        self.assertLess(body.index('table.sort(candidates'), body.index('table.insert(g.units,'))
        self.assertLess(body.index('table.sort(candidates'), body.index('self.seen[u]=true'))
        self.assertIn("local orderId=idOk and entityNumber(id) or nil", body)
        self.assertIn('if orderId and orderId>=1 and not ids[orderId] then', body)
        self.assertIn('for _,candidate in ipairs(candidates) do', body)
        self.assertNotIn('for i=1,num do\n        local u=near[i]\n        if adopted>=', body, 'the old engine-order loop')
        self.assertIn("assemblyLog(g,'bind_adopted','unit='..tostring(candidate.id)..' bp='..tostring(bp))", body)
        # The read pass is the v188 eligibility text, unchanged.
        before = read(MOD188, 'lua/runtime.lua')
        old = before[before.index('function Methods:AdoptPresentUnits(g, f)'):before.index('function Methods:UpdateRallyScan(g)')]
        for line in ("if not own(u,g.army) or not mobile(u) or u:GetFractionComplete()~=1 then return false end",
                     "local attached=u:IsUnitState('Attached')",
                     "if attached~=nil and attached~=false then return false end",
                     "and distance(pos,fpos)<=radius*radius then",
                     "and distance(pos,{os.x,0,os.z})<=os.radius*os.radius then",
                     "if idleRegistryIncomplete then return adopted end",
                     "if adopted>=TUNING.STAGE_MAX_BATCH or size(g.units)>=512 then break end",
                     "phase='held',departed=true,commanded=true,staged=false,",
                     "heldTick=GetGameTick(),tick=GetGameTick(),baseline={},idleClaim=true})"):
            self.assertIn(line, old, line)
            self.assertIn(line, body, line)

    def test_the_pin_breaks_an_equal_distance_by_entity_id(self):
        runtime = read(MOD189, 'lua/runtime.lua')
        body = runtime[runtime.index('local function pickupTarget(army, x, z, wantedKind)'):runtime.index('local function queueStepMatches(c, step)')]
        self.assertIn('local best,bestDistance,bestId', body)
        self.assertIn('if bestDistance==nil or distance<bestDistance then', body)
        self.assertIn('elseif distance==bestDistance then', body)
        self.assertIn('if id~=nil and (bestId==nil or id<bestId) then best,bestId=unit,id end', body)
        self.assertNotIn('and (bestDistance==nil or distance<bestDistance) then', body, 'the v188 strict pick')

    def test_the_locks_say_what_must_not_be_done(self):
        for name in ('lua/runtime.lua', 'lua/succession.lua', 'lua/composition.lua'):
            lines = read(MOD189, name).splitlines()
            for index, line in enumerate(lines):
                if '[DESYNC-FIX Z8][ИНВАРИАНТ]' in line or '[DESYNC-FIX Z9][ИНВАРИАНТ]' in line:
                    lock = []
                    for following in lines[index:]:
                        if not following.strip().startswith('--'):
                            break
                        lock.append(following.strip()[2:].strip())
                    text = ' '.join(lock)
                    self.assertTrue('не контрактен' in text or 'адрес у клиентов разный' in text, (name, text))
                    self.assertIn('НЕ ', text, name)
                    self.assertIn('REPORT.md §4.5', text, name)
        self.assertNotIn('[DESYNC-FIX', read(MOD189, 'lua/ui.lua').replace('[DESYNC-FIX Z0]', ''))


# ---------------------------------------------------------------------------
# 3. Z8: the sim, running (T9: the engine's list reversed)
# ---------------------------------------------------------------------------

ADOPTION_WORLD = '''
  main=fac(100,200,200,3)
  g=group(main,'t3',5)
  g.enabled=true; g.required={t3=5}
  -- Eight finished, idle, own t3 at the factory; none tracked yet.
  present={}
  for _,id in ipairs({3007,3001,3005,3003,3008,3002,3006,3004}) do
    local u=make(id,false,1); u.bp='t3'; u.EntityId=id; u.fraction=1
    u.pos={200+math.mod(id,3),0,200+math.mod(id,5)}
    present[table.getn(present)+1]=u
  end
  reversed={}
  for i=table.getn(present),1,-1 do reversed[table.getn(reversed)+1]=present[i] end
  rectCalls=0
  function GetUnitsInRect(x1,z1,x2,z2) rectCalls=rectCalls+1; return engineOrder end
  function adopted()
    local out={}
    for _,e in ipairs(g.units) do if e.idleClaim then out[table.getn(out)+1]=e.object.id end end
    return out
  end
'''


class AdoptionCase(audit.ModelCase):
    """The v131 factory world on the v189 sim: AdoptPresentUnits with the list in both orders."""

    def setUp(self):
        self.semantics = fa_lua.engine_length_semantics()
        self.semantics.__enter__()
        audit.boot_model(self, mod=MOD189)

    def adopted(self, order):
        self.runlua(ADOPTION_WORLD + '''
          engineOrder=%s
          local n=rt:AdoptPresentUnits(g,main)
          assert(rectCalls==1,'one query')
          result={n=n,ids=adopted()}
        ''' % order)
        ids = self.lua.eval('result.ids')
        return self.lua.eval('result.n'), [ids[i] for i in range(1, len(ids) + 1)]

    def test_the_five_lowest_entity_ids_are_adopted_whichever_way_the_engine_lists_them(self):
        count, forward = self.adopted('present')
        self.assertEqual(count, 5)
        self.assertEqual(forward, [3001, 3002, 3003, 3004, 3005])
        self.lua = None
        self.setUp()
        count, backward = self.adopted('reversed')
        self.assertEqual(count, 5)
        self.assertEqual(backward, forward)

    def test_the_log_names_the_entity_ids_in_the_same_order(self):
        self.adopted('reversed')
        lines = self.lua.eval("lines('event=bind_adopted')")
        units = [re.search(r'unit=(\d+)', lines[i]).group(1) for i in range(1, len(lines) + 1)]
        self.assertEqual(units, ['3001', '3002', '3003', '3004', '3005'])
        self.assertTrue(all('bp=t3' in lines[i] for i in range(1, len(lines) + 1)))

    def test_the_batch_limit_and_the_deficit_still_hold(self):
        self.runlua(ADOPTION_WORLD + '''
          g.required={t3=12}
          for _,id in ipairs({3010,3011,3012,3013}) do
            local u=make(id,false,1); u.bp='t3'; u.EntityId=id; u.fraction=1; u.pos={201,0,201}
            present[table.getn(present)+1]=u
          end
          engineOrder=present
          local n=rt:AdoptPresentUnits(g,main)
          assert(n==8,'STAGE_MAX_BATCH: '..tostring(n))
          result={ids=adopted()}
        ''')
        ids = self.lua.eval('result.ids')
        self.assertEqual([ids[i] for i in range(1, len(ids) + 1)], [3001, 3002, 3003, 3004, 3005, 3006, 3007, 3008])

    def test_a_unit_already_tracked_or_quarantined_is_not_a_candidate(self):
        self.runlua(ADOPTION_WORLD + '''
          engineOrder=reversed
          rt.seen[present[2]]=true           -- 3001 is tracked
          rt:AdoptPresentUnits(g,main)
          result={ids=adopted()}
        ''')
        ids = self.lua.eval('result.ids')
        self.assertEqual([ids[i] for i in range(1, len(ids) + 1)], [3002, 3003, 3004, 3005, 3006])

    def test_a_unit_without_a_readable_entity_id_is_left_for_the_rally_claim(self):
        self.runlua(ADOPTION_WORLD + '''
          engineOrder=reversed
          present[2].GetEntityId=function() error('no id') end    -- 3001
          present[4].GetEntityId=function() return 'наверное' end -- 3003
          rt:AdoptPresentUnits(g,main)
          result={ids=adopted()}
        ''')
        ids = self.lua.eval('result.ids')
        self.assertEqual([ids[i] for i in range(1, len(ids) + 1)], [3002, 3004, 3005, 3006, 3007])

    def test_a_duplicate_entity_id_is_adopted_once(self):
        self.runlua(ADOPTION_WORLD + '''
          local twin=make(3001,false,1); twin.bp='t3'; twin.EntityId=3001; twin.fraction=1; twin.pos={201,0,201}
          engineOrder={twin,present[2],present[1]}  -- 3001, 3001, 3007
          g.required={t3=3}
          local n=rt:AdoptPresentUnits(g,main)
          result={n=n,ids=adopted()}
        ''')
        ids = self.lua.eval('result.ids')
        self.assertEqual(self.lua.eval('result.n'), 2)
        self.assertEqual([ids[i] for i in range(1, len(ids) + 1)], [3001, 3007])


PIN_WORLD = '''
  byId={}
  function GetUnitById(id) return byId[id] end
  function pinUnit(id,x,z,army)
    local u=make(id,false,army or 2); u.EntityId=id; u.pos={x,0,z}
    function u:BeenDestroyed() return false end
    function u:GetHealth() return 100 end
    byId[id]=u
    return u
  end
  function GetUnitsInRect(x1,z1,x2,z2) return engineOrder end
  function pin(x,z)
    local r=rt:Action(1,'trajectory_create',{},nil,{name='raid'})
    assert(r and r.key=='trajectory_ok',tostring(r and r.key))
    local data={id=1,x=x,z=z,index=1,waypoint='attack'}
    r=rt:Action(1,'trajectory_point_add',{},nil,data)
    assert(r and r.key=='trajectory_ok',tostring(r and r.key))
    return data.target and data.target.id
  end
'''


def install_with_trajectory(lua, mod):
    """The v131 world plus the real trajectory model (the fixture leaves the stub)."""
    install(lua, mod)
    lua.globals().PSGTrajectory152 = lua.execute((mod / 'lua/trajectory.lua').read_text(encoding='utf-8'))


install = fixture.install_chain_diagnostics


class PinCase(audit.ModelCase):
    """pickupTarget: the nearest unit; at an equal distance the lower EntityId, in both orders."""

    def setUp(self):
        self.semantics = fa_lua.engine_length_semantics()
        self.semantics.__enter__()
        with patch.object(fixture, 'install_chain_diagnostics', install_with_trajectory):
            audit.boot_model(self, mod=MOD189)

    def test_two_units_at_the_same_distance_give_the_lower_entity_id_in_both_orders(self):
        self.runlua(PIN_WORLD + '''
          local a=pinUnit(4712,303,300); local b=pinUnit(4711,297,300)
          engineOrder={a,b}; forward=pin(300,300)
        ''')
        self.assertEqual(self.lua.eval('forward'), 4711)
        self.lua = None
        self.setUp()
        self.runlua(PIN_WORLD + '''
          local a=pinUnit(4712,303,300); local b=pinUnit(4711,297,300)
          engineOrder={b,a}; backward=pin(300,300)
        ''')
        self.assertEqual(self.lua.eval('backward'), 4711)

    def test_the_nearer_unit_still_wins_over_a_lower_id(self):
        self.runlua(PIN_WORLD + '''
          local near=pinUnit(9000,301,300); local far=pinUnit(1,305,300)
          engineOrder={far,near}; picked=pin(300,300)
        ''')
        self.assertEqual(self.lua.eval('picked'), 9000)

    def test_three_at_the_same_distance_in_six_orders(self):
        for order in ('{a,b,c}', '{a,c,b}', '{b,a,c}', '{b,c,a}', '{c,a,b}', '{c,b,a}'):
            self.lua = None
            self.setUp()
            self.runlua(PIN_WORLD + '''
              a=pinUnit(4713,300,304); b=pinUnit(4711,304,300); c=pinUnit(4712,296,300)
              engineOrder=%s; picked=pin(300,300)
            ''' % order)
            self.assertEqual(self.lua.eval('picked'), 4711, order)

    def test_an_own_unit_is_not_an_attack_target_whatever_the_order(self):
        for order in ('{own,foe}', '{foe,own}'):
            self.lua = None
            self.setUp()
            self.runlua(PIN_WORLD + '''
              own=pinUnit(5,303,300,1); foe=pinUnit(6,297,300,2)
              engineOrder=%s; picked=pin(300,300)
            ''' % order)
            self.assertEqual(self.lua.eval('picked'), 6, order)


# ---------------------------------------------------------------------------
# 3. Z9: the catalogue with pairs reversed (T9)
# ---------------------------------------------------------------------------

class CatalogueCase(audit.ModelCase):
    def setUp(self):
        self.semantics = fa_lua.engine_length_semantics()
        self.semantics.__enter__()
        audit.boot_model(self, mod=MOD189)

    def catalogue(self, reverse):
        self.runlua('''
          main=fac(100,200,200,3); g=group(main,'t3',5)
          for _,bp in ipairs({'zeta','alpha','mid','omega','beta'}) do
            __blueprints[bp]={BlueprintId=bp,CategoriesHash={MOBILE=true,LAND=true},SizeX=1,SizeZ=1,
              Footprint={SizeX=1,SizeZ=1},Physics={MotionType='RULEUMT_Land'}}
          end
          local can=main.CanBuild
          function main:CanBuild(bp) return __blueprints[bp]~=nil or can(self,bp) end
        ''')
        if reverse:
            self.runlua('''
              local plain=pairs
              function pairs(t)
                local keys={}
                for k in plain(t) do keys[table.getn(keys)+1]=k end
                local i=table.getn(keys)+1
                return function()
                  i=i-1
                  if i>=1 then return keys[i],t[keys[i]] end
                end
              end
            ''')
        self.runlua('g.catalogue=nil; result=rt:Catalogue(g)')
        result = self.lua.eval('result')
        return [result[i] for i in range(1, len(result) + 1)]

    def test_the_catalogue_is_the_same_list_with_pairs_reversed(self):
        forward = self.catalogue(False)
        self.assertEqual(forward, sorted(forward))
        for name in ('alpha', 'beta', 'mid', 'omega', 'zeta'):
            self.assertIn(name, forward)
        self.lua = None
        self.setUp()
        self.assertEqual(self.catalogue(True), forward)


# ---------------------------------------------------------------------------
# 4. the engine's limits
# ---------------------------------------------------------------------------

class EngineLimitTests(unittest.TestCase):
    FILES = ('lua/runtime.lua', 'lua/service.lua', 'lua/ui.lua', 'lua/succession.lua', 'lua/composition.lua',
             'hook/lua/SimCallbacks.lua', 'hook/lua/UserSync.lua', 'hook/lua/ui/game/gamemain.lua')

    def test_the_upvalue_limit_holds(self):
        import check_lua51_upvalues as scanner
        for name in self.FILES:
            self.assertEqual(scanner.check_file(MOD189 / name), [], name)

    @unittest.skipUnless(LUA50, 'LUA50 is not set')
    def test_every_changed_file_compiles_under_lua_5_0(self):
        for name in self.FILES:
            script = ('local f,err=loadfile(%r); if not f then io.stderr:write(err); os.exit(1) end'
                      % str(MOD189 / name))
            result = subprocess.run([LUA50, '-e', script], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, name + ': ' + result.stderr)


if __name__ == '__main__':
    unittest.main()
