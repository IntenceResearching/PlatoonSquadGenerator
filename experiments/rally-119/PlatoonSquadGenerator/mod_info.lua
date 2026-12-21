name = "Platoon Squad Generator v119 (ring slot deadlock fix)"
uid = "platoon_squad_generator_119"
version = 119
author = "MacJoystick"
copyright = "MIT License. Copyright (c) 2026 MacJoystick (https://github.com/IntenceResearching). Hooked FAF/Gas Powered Games files retain their original copyrights."
github = "https://github.com/IntenceResearching/PlatoonSquadGenerator"
description = "v119 fixes the staging deadlock the owner hit while testing v118 (game_28300326: no squad assembled, 58x ring_slots_busy, zero dispatches): Lua 5.0 math.mod is C fmod, so the ring-slot distance math.mod(cand-k,8) returned negative values for every occupied slot k greater than the candidate and blocked the whole ring once slots 1,4,7 were taken. The circle distance is sign-safe now (Lua 5.0 has no '%' operator), approach_submitting logs slot= and phase=, and when the ring is genuinely full a third phase reuses a staged slot (never a moving flight's slot, so game 28281071 separation between concurrent flights still holds) instead of waiting forever. Keeps v118 parallel flights (APPROACH_MAX_FLIGHTS=2), the centre guard, the v117 dense-base rally query split and 4096 bound, the v116 handleless issued reconciliation, and the v114 [PSG_PERF] numeric clock."
selectable = true
enabled = true
exclusive = false
ui_only = false
requires = {}
conflicts = {}
