@echo off
setlocal
title RR late-mission load test - rts-core-engine 0.5.8, vanilla map, no mods
cd /d "%~dp0"

rem =====================================================================
rem Red Revenge (Coalition Mission 5), Hard, vault map, NO sim mods
rem (--mod is never passed, so installed mods stay off).
rem Headless at flat-out speed. rr_rig.lua keeps the idle player alive
rem and closes the objective gates (lab capture, factory clears, jammer)
rem so the timer chain reaches Part 4 - the last expansion - unattended.
rem Then it just runs: watch "stage ms/tick" in rr_run.log.
rem 30000 ticks = 50 sim-minutes: Part1 fast-forwarded by the rig (~5 min),
rem Part2 waits out its 15 min timer, Part4 gets ~25+ min of measured load.
rem =====================================================================

set TICKS=20000
set DIFFICULTY=3
set SEED=7
set RIG=%~dp0rr_rig.lua
set MAP=/maps/faf_coop_operation_red_revenge.v0002/faf_coop_operation_red_revenge_scenario.lua

rem --- engine exe: this folder (release layout) or any subfolder under it
set EXE=
for %%F in (rts-core-engine.exe rts.exe engine.exe) do if not defined EXE if exist "%~dp0%%F" set "EXE=%~dp0%%F"
if not defined EXE for /r "%~dp0" %%F in (rts-core-engine.exe rts.exe) do if not defined EXE set "EXE=%%F"
if not defined EXE (
    echo ERROR: engine exe not found next to this .cmd.
    echo Put rr_late.cmd AND rr_rig.lua into the folder with rts-core-engine.exe
    echo ^(or a parent folder of it^).
    pause
    exit /b 1
)
if not exist "%RIG%" (
    echo ERROR: rr_rig.lua not found next to this .cmd - copy both files together.
    pause
    exit /b 1
)
findstr /c:"rr_rig: v3 started" "%RIG%" >nul || (
    echo WARNING: rr_rig.lua next to this .cmd is an OLD version - no v3 marker found.
    echo Replace rr_rig.lua with the current one from the repo, same folder as this .cmd.
    pause
    exit /b 1
)

echo Engine : %EXE%
echo Map    : %MAP%
echo Rig    : %RIG%
echo Ticks  : %TICKS%  Difficulty: Hard  Mods: none
echo Log    : %~dp0rr_run.log
echo.
echo The mission runs unattended at flat-out speed. Do not close this window.
echo Progress: search rr_run.log for "rr_rig: tick" and "stage ms/tick".
echo.

"%EXE%" --headless --map %MAP% --difficulty %DIFFICULTY% --script "%RIG%" --ticks %TICKS% --seed %SEED% --log "%~dp0rr_run.log"

echo.
echo === tail: rig progress + stage lines ===
powershell -NoProfile -Command "Get-Content '%~dp0rr_run.log' -Tail 600 | Select-String 'stage ms/tick|rr_rig' | Select-Object -Last 16"
echo.
echo Send back the "stage ms/tick" lines AFTER "Part 4 reached" (that's the late-mission load).
pause
