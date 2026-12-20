name = "Platoon Squad Generator v116 (handleless issued reconciliation)"
uid = "platoon_squad_generator_116"
version = 116
author = "MacJoystick"
copyright = "MIT License. Copyright (c) 2026 MacJoystick (https://github.com/IntenceResearching). Hooked FAF/Gas Powered Games files retain their original copyrights."
github = "https://github.com/IntenceResearching/PlatoonSquadGenerator"
description = "v116 reconciles the production ledger for requests issued without a descriptor (E-11: a successful IssueBuildFactory may return nil). The units of every handleless request are now tracked in their own reservation (production handlelessPending) and are settled by the same observed build starts that debit `issued`; when the whole handleless portion for a blueprint has been matched the runtime logs event=production_handleless_reconciled instead of only accumulating a call counter. The periodic status line and the blocked diagnostic now print handleless={bp=n}, so an unreconciled handleless reservation is visible rather than implied, and a dead quiet ledger is never retired while one is outstanding. The negative path is unchanged: a handleless request with no starts within the grace window still latches unknown_result and never reorders blindly. Keeps the v115 repeat observation, protective-latch recheck and patrol-rotation handling, and the v114 numeric clock for the order-hint throttle and [PSG_PERF]."
selectable = true
enabled = true
exclusive = false
ui_only = false
requires = {}
conflicts = {}
