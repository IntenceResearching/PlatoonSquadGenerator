name = "Platoon Squad Generator v115 (repeat observation, latch recheck, dispatch rotation)"
uid = "platoon_squad_generator_115"
version = 115
author = "MacJoystick"
copyright = "MIT License. Copyright (c) 2026 MacJoystick (https://github.com/IntenceResearching). Hooked FAF/Gas Powered Games files retain their original copyrights."
github = "https://github.com/IntenceResearching/PlatoonSquadGenerator"
description = "v115 fixes three stalls seen in game_28294802. (1) Every group ended at production status=repeat_unknown because the repeat checkbox was read only as the UI enable preflight and then discarded; the UI now sends its IsRepeatQueue() reading with the 1 s native sample, the sim stores it as an observation that never overrides a hook transition, and an unreadable value still refuses to order. (2) Protective latches (rally_changed from tick 898, guard_changed from tick 3445) never cleared; they are now re-examined each tick and clear only after the same condition is positively re-read on two ticks with a quiet request ledger. (3) Complete squads were forgotten with dispatch_forgot reason=foreign because a looping Patrol step rotates in the engine queue; a contiguous rotation is reported as patrol_rotated and no longer closes the record, and the remaining foreign case logs the offending unit and its first live queue entry. Also: status now shows the latch that is actually holding the group instead of the last recovery pass, and three status texts missing from localization are added. Keeps the v114 numeric clock for the order-hint throttle and [PSG_PERF]."
selectable = true
enabled = true
exclusive = false
ui_only = false
requires = {}
conflicts = {}
