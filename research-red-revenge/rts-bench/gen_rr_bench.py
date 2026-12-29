#!/usr/bin/env python3
"""Generate rts-core-engine stress scenes from the Red Revenge lag estimates.

Writes, into ./vault (gitignored) and ./scenes:
  vault/maps/rr_bench/rr_bench_{scenario,save,script}.lua
      a 4-army skirmish scenario on the real Red Revenge .scmap (copied from
      ../maps/FAF_Coop_Operation_Red_Revenge/), start markers at the real
      base centroids measured from the mission save
  vault/maps/FAF_Coop_Operation_Red_Revenge/*.scmap   (terrain only)
  scenes/<variant>.lua   one stress script per variant (pattern: the engine's
      own dev/scenes/stress/stress.lua + land.lua)

Entity counts per variant come from RED-REVENGE-LAG-ANALYSIS.md (Hard):
  RR D3 prebuilt 2256 (structures ~1792), enemy production potential 3972
  mobiles (Seraphim+Order+QAI), realised late-game mass ~5000-8000 entities.
  Rebels Rest D3 prebuilt 3324 (structures 2713), potential 3495 mobiles.
Naval (15% of RR potential) is excluded: land+air is 85% and needs no water
pathing; the exclusion is constant across variants, so ratios hold.

Scene behaviour mirrors a late RR fight, not a fresh skirmish: static base
structures at the real base spots, mobile blocks staged at a mid-map front,
full vision (land.lua does the same), then formation aggressive moves into
each other. Measured window starts after the march (see parse_results.py).
"""
import json
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
VAULT = os.path.join(HERE, "vault")
MAP_DIR = os.path.join(VAULT, "maps", "rr_bench")
SCMAP_DIR = os.path.join(VAULT, "maps", "FAF_Coop_Operation_Red_Revenge")
SCMAP_SRC = os.path.normpath(os.path.join(
    HERE, "..", "maps", "FAF_Coop_Operation_Red_Revenge",
    "FAF_Coop_Operation_Red_Revenge.scmap"))
SCENES = os.path.join(HERE, "scenes")

FACTIONS = {
    "seraphim": dict(land=["xsl0201", "xsl0202", "xsl0303"], air="xsl0103",
                     fac="xsb0101", fab="xsb1102", wall="xsb5101"),
    "aeon":     dict(land=["ual0201", "ual0202", "ual0303"], air="ual0103",
                     fac="uab0101", fab="uab1102", wall="uab5101"),
    "cybran":   dict(land=["url0107", "url0202", "url0303"], air="url0103",
                     fac="urb0101", fab="urb1102", wall="urb5101"),
    "uef":      dict(land=["uel0201", "uel0202", "uel0303"], air="uel0103",
                     fac="ueb0101", fab="ueb1102", wall="ueb5101"),
}

# Army name -> (faction key, marker/base x,z, mobile staging x,z, target x,z)
# Base/staging coords are centroids from the RR save (1024x1024 map):
# Seraphim P3 base ~(175,91), Order P3 base ~(720,124), QAI ~(87,270),
# Player1 start (201,889). Fronts/targets are mid-map/south land points.
ARMIES = {
    "SERAPHIM_AI": dict(faction="seraphim", base=(175, 91),   front=(300, 430), target=(275, 700)),
    "ORDER_AI":    dict(faction="aeon",     base=(720, 124),  front=(700, 430), target=(275, 700)),
    "QAI_AI":      dict(faction="cybran",   base=(87, 270),   front=(200, 430), target=(275, 700)),
    "PLAYER1":     dict(faction="uef",      base=(201, 889),  front=(250, 700), target=(400, 430)),
}

# structures (static proxy mix) per army, RR D3 census.
RR_STRUCTURES = {"SERAPHIM_AI": 834, "ORDER_AI": 475, "QAI_AI": 155, "PLAYER1": 328}
# enemy mobile potential split (of 4000 ~= measured 3972), player mobiles 800.
RR_ENEMY_SPLIT = {"SERAPHIM_AI": 1900, "ORDER_AI": 1900, "QAI_AI": 200}


def variant_data(mobiles, structures, faction_overrides=None):
    """Full per-army table for one variant -> Lua literal + entity totals."""
    out = {}
    total_s = total_m = 0
    for name, spec in ARMIES.items():
        fac = (faction_overrides or {}).get(name, spec["faction"])
        f = FACTIONS[fac]
        n_mob = mobiles.get(name, 0)
        n_str = structures.get(name, 0)
        total_s += n_str
        total_m += n_mob
        out[name] = dict(f, structures=n_str, mobiles=n_mob,
                         base=list(spec["base"]), front=list(spec["front"]),
                         target=list(spec["target"]))
    return lua_table(out), total_s + total_m, total_s, total_m


def lua_table(d):
    def val(v):
        if isinstance(v, dict):
            return lua_table(v)
        if isinstance(v, list):
            return "{" + ", ".join(val(x) for x in v) + "}"
        return json.dumps(v)
    return "{\n" + ",\n".join(f"        [{json.dumps(k)}] = {val(v)}" for k, v in d.items()) + "\n    }"


def scaled(split, factor):
    return {k: int(round(v * factor)) for k, v in split.items()}


def build_variants():
    v = {}
    player = {"PLAYER1": 800}
    # rr_vanilla: full late-game RR mass.
    v["rr_vanilla"] = variant_data({**RR_ENEMY_SPLIT, **player}, RR_STRUCTURES)
    # rr_compacted: enemy mobiles halved (the mod's COMPACT_FACTOR=2 effect on
    # entity count; stat doubling does not materially change per-tick cost).
    v["rr_compacted"] = variant_data({**scaled(RR_ENEMY_SPLIT, 0.5), **player}, RR_STRUCTURES)
    # rebels_rest: the no-lag comparator. Two UEF enemy armies (folds the
    # Seraphim/Order slots onto UEF stats), structures 2713, potential 3495.
    v["rebels_rest"] = variant_data(
        {"SERAPHIM_AI": 1750, "ORDER_AI": 1745, **player},
        {"SERAPHIM_AI": 1360, "ORDER_AI": 1353, "QAI_AI": 0, "PLAYER1": 0},
        faction_overrides={"SERAPHIM_AI": "uef", "ORDER_AI": "uef"})
    # scaling curve: fixed RR structures, enemy mobiles swept.
    for n in (1000, 2000, 3000, 6000):
        split = scaled(RR_ENEMY_SPLIT, n / 4000.0)
        v[f"curve_{n}"] = variant_data({**split, **player}, RR_STRUCTURES)
    return v


SCENE_TEMPLATE = """-- GENERATED by gen_rr_bench.py from RED-REVENGE-LAG-ANALYSIS.md estimates.
-- Variant: __VARIANT__  (entities __TOTAL__ = structures __NSTRUCT__ + mobiles __NMOB__)
-- Pattern: engine dev/scenes/stress/stress.lua + land.lua (full vision,
-- formation aggressive move). Static structures are proxy mixes
-- (factory/mass-fab/wall) - only their tick cost as entities matters here.
local ScenarioUtils = import('/lua/sim/ScenarioUtilities.lua')
local ScenarioFramework = import('/lua/ScenarioFramework.lua')

local VARIANT = '__VARIANT__'
local AIR_SHARE = 0.35
local ARMY_DATA = __ARMY_DATA__

local function SpawnBlock(army, bps, at, n, yOff, spacing)
    local units = {}
    if n <= 0 then return units end
    local cols = math.ceil(math.sqrt(n))
    for k = 0, n - 1 do
        local bp = bps[math.mod(k, table.getn(bps)) + 1]
        local x = at[1] + (math.mod(k, cols) - cols / 2) * spacing
        local z = at[3] + (math.floor(k / cols) - cols / 2) * spacing
        local u = CreateUnitHPR(bp, army, x, GetTerrainHeight(x, z) + (yOff or 0), z, 0, 0, 0)
        if u then table.insert(units, u) end
    end
    return units
end

local function Off(at, dx, dz)
    return {at[1] + dx, 0, at[3] + dz}
end

ForkThread(function()
    WaitTicks(1)
    local w, h = GetMapSize()
    local cx, cz = w / 2, h / 2
    local radius = math.sqrt(w * w + h * h) / 2 + 10

    -- caps off, full vision (land.lua pattern): targeting must not be the
    -- thing that differs between variants.
    for i, brain in ArmyBrains do
        if ARMY_DATA[brain.Name] then
            SetArmyUnitCap(i, 100000)
            ScenarioFramework.CreateVisibleAreaLocation(radius, {cx, 0, cz}, 0, brain)
        end
    end
    -- FFA: every army fights every other (player included).
    local names = {}
    for name in pairs(ARMY_DATA) do table.insert(names, name) end
    for _, ai in ArmyBrains do
        for _, aj in ArmyBrains do
            if ai.Army ~= aj.Army then SetAlliance(ai.Army, aj.Army, 'Enemy') end
        end
    end

    local totalStruct, totalMob = 0, 0
    local armies = {}
    for i, brain in ArmyBrains do
        local d = ARMY_DATA[brain.Name]
        if d then
            local nFac = math.floor(d.structures * 0.15)
            local nFab = math.floor(d.structures * 0.35)
            local nWall = d.structures - nFac - nFab
            SpawnBlock(brain.Name, {d.fac}, Off(d.base, -60, -60), nFac, 0, 7)
            SpawnBlock(brain.Name, {d.fab}, d.base, nFab, 0, 7)
            SpawnBlock(brain.Name, {d.wall}, Off(d.base, 60, 60), nWall, 0, 7)
            totalStruct = totalStruct + d.structures

            local nAir = math.floor(d.mobiles * AIR_SHARE)
            local nLand = d.mobiles - nAir
            local land = SpawnBlock(brain.Name, d.land, d.front, nLand, 0, 2.5)
            local air = SpawnBlock(brain.Name, {d.air}, d.front, nAir, 40, 6)
            totalMob = totalMob + nLand + nAir
            table.insert(armies, {name = brain.Name, data = d, land = land, air = air})
            WaitTicks(1)
        end
    end
    LOG('rr_est variant=', VARIANT, ' structures=', totalStruct, ' mobiles=', totalMob,
        ' spawned by tick ', GetGameTick())

    WaitSeconds(2)
    for _, a in armies do
        local t = {a.data.target[1], GetTerrainHeight(a.data.target[1], a.data.target[2]), a.data.target[2]}
        if table.getn(a.land) > 0 then
            IssueFormAggressiveMove(a.land, t, 'AttackFormation')
        end
        if table.getn(a.air) > 0 then
            IssueAggressiveMove(a.air, t)
        end
    end
    LOG('rr_est everyone ordered at tick ', GetGameTick())

    while true do
        WaitSeconds(10)
        local alive = 0
        for _, a in armies do
            for _, u in a.land do if not u.Dead then alive = alive + 1 end end
            for _, u in a.air do if not u.Dead then alive = alive + 1 end end
        end
        LOG('rr_est tick ', GetGameTick(), ' mobiles alive ', alive)
    end
end)
"""

SCENARIO_LUA = """version = 3
ScenarioInfo = {{
    name = "RR estimates bench (rts-core-engine stress)",
    description = "Generated by research-red-revenge/rts-bench/gen_rr_bench.py: "
        .. "entity counts from RED-REVENGE-LAG-ANALYSIS.md on the real Red Revenge terrain.",
    type = 'skirmish',
    starts = true,
    preview = '',
    size = {{1024, 1024}},
    map = '/maps/FAF_Coop_Operation_Red_Revenge/FAF_Coop_Operation_Red_Revenge.scmap',
    save = '/maps/rr_bench/rr_bench_save.lua',
    script = '/maps/rr_bench/rr_bench_script.lua',
    norushradius = 0,
    Configurations = {{
        ['standard'] = {{
            teams = {{
                {{ name = 'FFA', armies = {{'SERAPHIM_AI','ORDER_AI','QAI_AI','PLAYER1',}} }},
            }},
            customprops = {{
            }},
        }},
    }}}}
"""

MAP_SCRIPT_LUA = """local ScenarioUtils = import('/lua/sim/ScenarioUtilities.lua')

function OnPopulate()
    ScenarioUtils.InitializeArmies()
end

function OnStart(self)
end
"""


def save_lua():
    markers = []
    armies = []
    for idx, (name, spec) in enumerate(ARMIES.items(), start=1):
        x, z = spec["base"]
        markers.append(f"""                ['{name}'] = {{
                    ['color'] = STRING( 'ff800080' ),
                    ['type'] = STRING( 'Blank Marker' ),
                    ['prop'] = STRING( '/env/common/props/markers/M_Blank_prop.bp' ),
                    ['orientation'] = VECTOR3( 0, 0, 0 ),
                    ['position'] = VECTOR3( {x}.5, 0, {z}.5 ),
                }},""")
        armies.append(f"""        ['{name}'] =
        {{
            personality = '',
            plans = '',
            color = 0,
            faction = 0,
            Economy = {{ mass = 0, energy = 0, }},
            Alliances = {{ }},
            ['Units'] = GROUP {{
                orders = '',
                platoon = '',
                Units = {{
                    ['INITIAL'] = GROUP {{ orders = '', platoon = '', Units = {{ }}, }},
                }},
            }},
            PlatoonBuilders = {{ next_platoon_builder_id = '0', Builders = {{ }}, }},
        }},""")
    return ("Scenario = {\n"
            "    next_area_id = '1',\n"
            "    Props = { },\n"
            "    Areas = { },\n"
            "    MasterChain = {\n"
            "        ['_MASTERCHAIN_'] = {\n"
            "            Markers = {\n"
            + "\n".join(markers) + "\n"
            "            },\n"
            "        },\n"
            "    },\n"
            "    Chains = { },\n"
            "    next_queue_id = '1',\n"
            "    Orders = { },\n"
            "    next_platoon_id = '1',\n"
            "    Platoons = { },\n"
            "    next_army_id = '5',\n"
            "    next_group_id = '5',\n"
            "    next_unit_id = '1',\n"
            "    Armies =\n"
            "    {\n"
            + "\n".join(armies) + "\n"
            "    },\n"
            "}\n")


def main():
    os.makedirs(MAP_DIR, exist_ok=True)
    os.makedirs(SCMAP_DIR, exist_ok=True)
    os.makedirs(SCENES, exist_ok=True)
    if not os.path.exists(SCMAP_SRC):
        raise SystemExit(f"missing {SCMAP_SRC} (run from the repo checkout)")
    shutil.copyfile(SCMAP_SRC, os.path.join(
        SCMAP_DIR, "FAF_Coop_Operation_Red_Revenge.scmap"))
    with open(os.path.join(MAP_DIR, "rr_bench_scenario.lua"), "w") as f:
        f.write(SCENARIO_LUA)
    with open(os.path.join(MAP_DIR, "rr_bench_save.lua"), "w") as f:
        f.write(save_lua())
    with open(os.path.join(MAP_DIR, "rr_bench_script.lua"), "w") as f:
        f.write(MAP_SCRIPT_LUA)

    variants = build_variants()
    print(f"{'variant':<16} {'total':>7} {'struct':>7} {'mobiles':>8}")
    for name, (data_lua, total, n_struct, n_mob) in sorted(variants.items()):
        scene = (SCENE_TEMPLATE
                 .replace("__VARIANT__", name)
                 .replace("__ARMY_DATA__", data_lua)
                 .replace("__TOTAL__", str(total))
                 .replace("__NSTRUCT__", str(n_struct))
                 .replace("__NMOB__", str(n_mob)))
        with open(os.path.join(SCENES, name + ".lua"), "w") as f:
            f.write(scene)
        print(f"{name:<16} {total:>7} {n_struct:>7} {n_mob:>8}")
    print(f"\nvault: {VAULT}\nscenes: {SCENES}")


if __name__ == "__main__":
    main()
