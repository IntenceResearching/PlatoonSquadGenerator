name = "Platoon Squad Generator"
uid = "platoon_squad_generator_160"
version = 160
author = "MacJoystick"
copyright = "MIT License. Copyright (c) 2026 MacJoystick (https://github.com/IntenceResearching). Hooked FAF/Gas Powered Games files retain their original copyrights."
url = "https://github.com/IntenceResearching/PlatoonSquadGenerator"
github = "https://github.com/IntenceResearching/PlatoonSquadGenerator"
description = "Factories gather finished units into squads at the main factory rally and send each full squad along your Move or Patrol route.\n"
    .. "Pick unit types and counts, queue several squads, let helper factories join in. Units you order at the squad's factory join the next squad. The Control switch decides what happens to a tracked unit you order away: on (green), it is taken back and the squad still gets its standard patrol; off (red), it leaves the squad and is adopted again once it stands idle at the rally. An experimental you attach in the Trajectory panel takes the two nearest squads and leads them with the wave, in one wide front by default; a second button gives the two squads back their own routes. When several experimentals are identified, a picker lists them by movement type -- amphibious, air, naval, land, then mixed -- and the pick follows what is available. Press a squad block to mark it for the experimental; the marked squad is taken first, then the best by anti-air tier and heavy count; an automatic pick waits for a squad of a higher tier if one is within two squads. A lone combat engineer (SACU) joins the nearest squad instead of standing alone. v158 fixes a Lua 5.0 parse error that stopped the panel from loading: modulo is math.mod, not the 5.1 % operator. v159 removes the remaining Lua 5.1 calls from the engine path: string.match and math.fmod do not exist in 5.0.\n"
    .. "AI disclosure: code, tests and documentation were made with substantial AI assistance; MacJoystick designs the gameplay and tests it in game.\n"
    .. "A squad the factory cannot make is skipped, and if the main factory is lost a helper takes over. Sim mod: every player needs it. v128, v129 and v138 ran in skirmish and co-op; v130 to v137 and v139 to v160 were not run in game. Ranked multiplayer and save/load are not verified.\n"
    .. "License: MIT, see LICENSE. Attribution: original mod author MacJoystick (https://github.com/IntenceResearching); hooked FAF/Gas Powered Games files keep their original copyrights.\n"
    .. "Bug reports (logs are welcome) in discord to power526."
selectable = true
enabled = true
exclusive = false
ui_only = false
requires = {}
conflicts = {}
