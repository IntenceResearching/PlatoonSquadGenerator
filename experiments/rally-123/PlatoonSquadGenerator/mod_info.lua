name = "Platoon Squad Generator v123 (rally unreachable + bind recount)"
uid = "platoon_squad_generator_123"
version = 123
author = "MacJoystick"
copyright = "MIT License. Copyright (c) 2026 MacJoystick (https://github.com/IntenceResearching). Hooked FAF/Gas Powered Games files retain their original copyrights."
github = "https://github.com/IntenceResearching/PlatoonSquadGenerator"
description = "v122 is the second step of the owner's speed-up plan: STAGE_TIMEOUT (no-progress detection for a staged unit that carries the mod's approach move) drops from 600 to 300 ticks, halving the detection latency that cost game_28298023 batch7 about 1700 ticks of retry churn (16 approach_timeout events, issued 15391, recovered 17983). The progress rule and the retry bound are unchanged: only a unit that has not moved for the whole window times out, and approach_timeout now logs stalled= for the before/after measurement. game_28300726 (v120) had zero timeouts after the v118/v119 ring-slot work -- this bounds the detector for when congestion recurs. Keeps the v121 air-route observation fix (per-entry queue validation, exit route), the v120 audit hardening, the v119 ring-slot deadlock fix, and all earlier fixes, including the [PSG_PERF] UI perf report."
selectable = true
enabled = true
exclusive = false
ui_only = false
requires = {}
conflicts = {}
