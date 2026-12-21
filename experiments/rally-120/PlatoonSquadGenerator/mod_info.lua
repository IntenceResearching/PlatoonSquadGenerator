name = "Platoon Squad Generator v120 (audit hardening)"
uid = "platoon_squad_generator_120"
version = 120
author = "MacJoystick"
copyright = "MIT License. Copyright (c) 2026 MacJoystick (https://github.com/IntenceResearching). Hooked FAF/Gas Powered Games files retain their original copyrights."
github = "https://github.com/IntenceResearching/PlatoonSquadGenerator"
description = "v120 closes four confirmed fragilities from the static audit: the optional probe.lua import in SimCallbacks is now individually pcall-guarded (an import error can no longer abort registration of the main SquadAssemblyPlaytest callback, and the WARN carries import_err=), SetLit records a button state only after the faces can actually be applied (a button without faces no longer claims the state and skips the later re-apply), factory counters and map markers retry a failed projection after about one second instead of staying disabled until recreation (WARN budget still caps log noise), and the native upgrade target identity PSGNativeUpgradeTarget is cleared when the build task stops or fails so no later observer can read a stale target. Keeps the v119 ring-slot deadlock fix, v118 parallel flights, and all earlier fixes, including the [PSG_PERF] UI perf report."
selectable = true
enabled = true
exclusive = false
ui_only = false
requires = {}
conflicts = {}
