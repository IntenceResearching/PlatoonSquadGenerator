name = "Platoon Squad Generator v118 (parallel approach flights)"
uid = "platoon_squad_generator_118"
version = 118
author = "MacJoystick"
copyright = "MIT License. Copyright (c) 2026 MacJoystick (https://github.com/IntenceResearching). Hooked FAF/Gas Powered Games files retain their original copyrights."
github = "https://github.com/IntenceResearching/PlatoonSquadGenerator"
description = "v118 shortens the wait between the last squad unit ready and the dispatch: up to two assembly approach batches now fly to the rally at once (APPROACH_MAX_FLIGHTS=2) instead of one micro-batch after another (game_28298023: serial attempts 26/28/30 kept the last units waiting minutes in the exit queue), each flight taking a ring slot at least 90 degrees from active and standing batches so concurrent formations never share a point (game 28281071 failure mode), and the centre is never stacked while another flight holds a point or members already stand on it. Keeps the v117 dense-base rally query split and 4096 bound, the v116 handleless issued reconciliation, the v115 repeat observation and protective-latch recheck, and the v114 [PSG_PERF] numeric clock."
selectable = true
enabled = true
exclusive = false
ui_only = false
requires = {}
conflicts = {}
