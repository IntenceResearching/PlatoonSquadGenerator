@echo off
setlocal
title RR LATE TEST v6 - rts-core-engine 0.5.8, vanilla map, no mods
cd /d "%~dp0"

rem =====================================================================
rem SINGLE FILE. Copy ONLY this .cmd into the ENGINE folder - the folder
rem that contains rts-core-engine.exe. On every run it regenerates
rem rr_rig.lua next to itself (base64 embedded below), so no stale rig
rem can ever be used. Rig source: research-red-revenge/rts-bench/rr_rig.lua
rem
rem Vanilla vault Red Revenge, Hard, headless, no mods. Per the engine
rem 0.5.8 sources: --script runs in shared globals after BeginSession,
rem but the mission script itself runs inside ScenarioInfo.Env, so the
rem rig takes Part2start -> Part3start -> Part4start from there, forces
rem MissionNumber on the shared ScenarioInfo, and the intros spawn
rem their bases before any cinematic wait. 20000 ticks, backend Part 4.
rem =====================================================================

set TICKS=20000
set DIFFICULTY=3
set SEED=7
set RIG=%~dp0rr_rig.lua
set B64=%~dp0rr_rig.b64
set MAP=/maps/faf_coop_operation_red_revenge.v0002/faf_coop_operation_red_revenge_scenario.lua

echo ============================================================
echo *** RR LATE TEST v6 - build 2026-12-29 ***
echo If rr_run.log says v5, v4 or v3 started, an OLD cmd was launched.
echo This .cmd folder: %~dp0
echo ============================================================
echo.

rem --- engine exe: this folder, parent folder, or any subfolder
set EXE=
for %%F in (rts-core-engine.exe rts.exe engine.exe) do if not defined EXE if exist "%~dp0%%F" set "EXE=%~dp0%%F"
if not defined EXE for %%F in (rts-core-engine.exe rts.exe engine.exe) do if not defined EXE if exist "%~dp0..\%%F" set "EXE=%~dp0..\%%F"
if not defined EXE for /r "%~dp0" %%F in (rts-core-engine.exe rts.exe) do if not defined EXE set "EXE=%%F"
if not defined EXE (
    echo ERROR: rts-core-engine.exe NOT FOUND.
    echo Searched: %~dp0 and all its subfolders.
    echo.
    echo Fix: copy THIS rr_late_v6.cmd INTO the folder that contains
    echo rts-core-engine.exe, then run it again from there.
    echo.
    pause
    exit /b 1
)
echo Engine exe found: %EXE%

rem --- regenerate rr_rig.lua from embedded base64: pure base64 lines only
>"%B64%" echo LS0gcnJfcmlnLmx1YSB2NjogZmFzdC1mb3J3YXJkIHJpZyBmb3IgdGhlIFJlZCBSZXZlbmdlIGxhdGUtbWlzc2lvbiBsb2FkIHRlc3QuCi0tIExvYWRlZCBi
>>"%B64%" echo eSB0aGUgZW5naW5lIHZpYSAtLXNjcmlwdCAoc2ltLCBhZnRlciBCZWdpblNlc3Npb24pLgotLQotLSBEZXNpZ24gaXMgdGFrZW4gZnJvbSB0aGUgcnRzLWNv
>>"%B64%" echo cmUtZW5naW5lIDAuNS44IHNvdXJjZXMsIG5vdCBndWVzc2VkOgotLSAgICogT25lIEx1YSBzdGF0ZS4gLS1zY3JpcHQgZXhlY3MgaW4gdGhlIHNoYXJlZCBn
>>"%B64%" echo bG9iYWxzIGFmdGVyCi0tICAgIEJlZ2luU2Vzc2lvbiAoZW5naW5lL3Nlc3Npb24ucnMgc2V0dXAoKSBvcmRlcikuCi0tICAgKiBTZXR1cFNlc3Npb24gKEZB
>>"%B64%" echo RiAvbHVhL3NpbUluaXQubHVhKSBydW5zCi0tICAgIGRvc2NyaXB0KFNjZW5hcmlvSW5mby5zY3JpcHQsIFNjZW5hcmlvSW5mby5FbnYpOiB0aGUgbWlzc2lv
>>"%B64%" echo biBzY3JpcHQKLS0gICAgZXhlY3V0ZXMgaW5zaWRlIHRoZSBTY2VuYXJpb0luZm8uRW52IG1vZHVsZSB0YWJsZSwgc28gUGFydDJzdGFydCAvCi0tICAgIFBh
>>"%B64%" echo cnQzc3RhcnQgLyBQYXJ0NHN0YXJ0IGxpdmUgaW4gRW52LCBOT1QgaW4gX0cgKHY0IHByb2JlczogbmlsKS4KLS0gICAgQmVnaW5TZXNzaW9uIGl0c2VsZiBj
>>"%B64%" echo YWxscyBTY2VuYXJpb0luZm8uRW52Lk9uUG9wdWxhdGUvT25TdGFydC4KLS0gICAqIEVudiBmYWxscyBiYWNrIHRvIF9HLCBzbyBFbnYgZnVuY3Rpb25zIHJl
>>"%B64%" echo YWQgdGhlIHNhbWUgc2hhcmVkCi0tICAgIFNjZW5hcmlvSW5mbyB0YWJsZSB0aGUgcmlnIHNlZXMgdmlhIHJhd2dldChfRywgJ1NjZW5hcmlvSW5mbycpLgot
>>"%B64%" echo LSAgICogVGhlIHY0IGZhaWx1cmUgbW9kZSBpcyBhdm9pZGVkOiBuZXZlciBjYWNoZSBTY2VuYXJpb0luZm8gYWNyb3NzCi0tICAgIHBvbGxzICh2NCBjYWNo
>>"%B64%" echo ZWQgYSBwcmUtSW50cm9QMSB0YWJsZSwgTWlzc2lvbk51bWJlciBzdGF5ZWQgbmlsLAotLSAgICBpbnRybyBndWFyZHMgZXhpdGVkIGluc3RhbnRseSwgemVy
>>"%B64%" echo byBiYXNlcyBzcGF3bmVkKS4KLS0gICAqIFNjZW5hcmlvRnJhbWV3b3JrLkRpYWxvZ3VlIGlzIG5vbi1ibG9ja2luZyAocXVldWUgKyBmb3JrKSwgYW5kCi0t
>>"%B64%" echo ICAgIENpbmVtYXRpY3MuRW50ZXJOSVNNb2RlIHJldHVybnMgaW1tZWRpYXRlbHkuIEluIEludHJvUDIgYW5kCi0tICAgIEludHJvUDQgdGhlIGJhc2Ugc3Bh
>>"%B64%" echo d25zIHNpdCBCRUZPUkUgdGhlIGNhbWVyYS9OSVMgd2FpdHMsIHNvIHRoZQotLSAgICBQYXJ0IDQgZW50aXR5IGxvYWQgc3Bhd25zIHJlZ2FyZGxlc3Mgb2Yg
>>"%B64%" echo YW55IGxhdGVyIGNpbmVtYXRpYyBwYXJrLgotLSAgICBJbnRyb1AxIGlzIGJ5cGFzc2VkIGVudGlyZWx5IChpdCBuZXZlciByZWFjaGVzIE1pc3Npb25QMSBo
>>"%B64%" echo ZWFkbGVzcykuCi0tIHY2OiBmcmVzaCBTY2VuYXJpb0luZm8gZXZlcnkgcG9sbCwgcGhhc2UgZnVuY3Rpb25zIGZyb20gU0kuRW52LAotLSBNM1AxIHN0dWIg
>>"%B64%" echo KyBmb3JjZWQgTWlzc2lvbk51bWJlciBvbiB0aGUgZnJlc2ggdGFibGUgYmVmb3JlIGVhY2ggY2FsbAotLSAoaW50cm8gZ3VhcmRzIHJlcXVpcmUgMS8yLzMp
>>"%B64%" echo LCBkb2ZpbGUgZmFsbGJhY2sgb25seSBpZiBFbnYgaXMgbWlzc2luZy4KLS0gS25vd24gbG9zczogUDRJbnRhdHRhY2tzIHdhdmVzIGFuZCBDaGVhdEluY29t
>>"%B64%" echo ZSByZWZyZXNoZXMgc2l0IGFmdGVyCi0tIHRoZSBOSVMgd2FpdHMgaW5zaWRlIHRoZSBpbnRyb3MgYW5kIG1heSBzdGF5IHVucmVhY2hhYmxlOyBiYXNlcyBh
>>"%B64%" echo bmQKLS0gcHJvZHVjdGlvbiBzcGF3biByZWdhcmRsZXNzLCBzbyB0aGUgbG9hZCBpcyByZWFsLCBzbGlnaHRseSBsb3cuCgpsb2NhbCBTQ1JJUFRfUEFUSCA9
>>"%B64%" echo ICcvbWFwcy9mYWZfY29vcF9vcGVyYXRpb25fcmVkX3JldmVuZ2UudjAwMDIvZmFmX2Nvb3Bfb3BlcmF0aW9uX3JlZF9yZXZlbmdlX3NjcmlwdC5sdWEnCgps
>>"%B64%" echo b2NhbCBmdW5jdGlvbiBHZXRTSSgpCiAgICByZXR1cm4gcmF3Z2V0KF9HLCAnU2NlbmFyaW9JbmZvJykKZW5kCgpsb2NhbCBmdW5jdGlvbiBHZXRFbnYoKQog
>>"%B64%" echo ICAgbG9jYWwgc2kgPSBHZXRTSSgpCiAgICBpZiBzaSB0aGVuCiAgICAgICAgcmV0dXJuIHNpLkVudgogICAgZW5kCiAgICByZXR1cm4gbmlsCmVuZAoKbG9j
>>"%B64%" echo YWwgZnVuY3Rpb24gUGxheWVyQnJhaW4oKQogICAgZm9yIF8sIGJyYWluIGluIEFybXlCcmFpbnMgZG8KICAgICAgICBpZiBicmFpbi5IdW1hbiB0aGVuCiAg
>>"%B64%" echo ICAgICAgICAgIHJldHVybiBicmFpbgogICAgICAgIGVuZAogICAgZW5kCiAgICByZXR1cm4gbmlsCmVuZAoKbG9jYWwgZnVuY3Rpb24gUHJvdGVjdFBsYXll
>>"%B64%" echo cigpCiAgICBsb2NhbCBicmFpbiA9IFBsYXllckJyYWluKCkKICAgIGlmIG5vdCBicmFpbiB0aGVuCiAgICAgICAgcmV0dXJuCiAgICBlbmQKICAgIGZvciBf
>>"%B64%" echo LCB1IGluIGlwYWlycyhicmFpbjpHZXRMaXN0T2ZVbml0cyhjYXRlZ29yaWVzLkNPTU1BTkQsIGZhbHNlKSBvciB7fSkgZG8KICAgICAgICB1LkNhbkJlS2ls
>>"%B64%" echo bGVkID0gZmFsc2UKICAgICAgICB1LkNhblRha2VEYW1hZ2UgPSBmYWxzZQogICAgZW5kCmVuZAoKbG9jYWwgZnVuY3Rpb24gUGhhc2VGbihuYW1lKQogICAg
>>"%B64%" echo bG9jYWwgZW52ID0gR2V0RW52KCkKICAgIGlmIGVudiB0aGVuCiAgICAgICAgbG9jYWwgZm4gPSByYXdnZXQoZW52LCBuYW1lKQogICAgICAgIGlmIGZuIH49
>>"%B64%" echo IG5pbCB0aGVuCiAgICAgICAgICAgIHJldHVybiBmbgogICAgICAgIGVuZAogICAgZW5kCiAgICByZXR1cm4gcmF3Z2V0KF9HLCBuYW1lKQplbmQKCmxvY2Fs
>>"%B64%" echo IGZ1bmN0aW9uIFByb2JlTG9nKHRhZykKICAgIGxvY2FsIHNpID0gR2V0U0koKQogICAgbG9jYWwgbW4gPSAtMQogICAgaWYgc2kgdGhlbgogICAgICAgIG1u
>>"%B64%" echo ID0gc2kuTWlzc2lvbk51bWJlciBvciAtMQogICAgZW5kCiAgICBMT0coJ3JyX3JpZzogJywgdGFnLAogICAgICAgICcgRW52PScsIHR5cGUoR2V0RW52KCkp
>>"%B64%" echo LAogICAgICAgICcgUGFydDJzdGFydD0nLCB0eXBlKFBoYXNlRm4oJ1BhcnQyc3RhcnQnKSksCiAgICAgICAgJyBQYXJ0M3N0YXJ0PScsIHR5cGUoUGhhc2VG
>>"%B64%" echo bignUGFydDNzdGFydCcpKSwKICAgICAgICAnIFBhcnQ0c3RhcnQ9JywgdHlwZShQaGFzZUZuKCdQYXJ0NHN0YXJ0JykpLAogICAgICAgICcgTWlzc2lvbk51
>>"%B64%" echo bWJlcj0nLCBtbikKZW5kCgpsb2NhbCBmdW5jdGlvbiBDYWxsUGhhc2UobmFtZSwgZXhwZWN0TU4pCiAgICBsb2NhbCBmbiA9IFBoYXNlRm4obmFtZSkKICAg
>>"%B64%" echo IGlmIHR5cGUoZm4pIH49ICdmdW5jdGlvbicgdGhlbgogICAgICAgIExPRygncnJfcmlnOiAnLCBuYW1lLCAnIG5vdCBhdmFpbGFibGUgeWV0ICh0eXBlPScs
>>"%B64%" echo IHR5cGUoZm4pLCAnKScpCiAgICAgICAgcmV0dXJuIGZhbHNlCiAgICBlbmQKICAgIGxvY2FsIHNpID0gR2V0U0koKQogICAgaWYgc2kgdGhlbgogICAgICAg
>>"%B64%" echo IGlmIG5hbWUgPT0gJ1BhcnQyc3RhcnQnIGFuZCBub3Qgc2kuTTNQMSB0aGVuCiAgICAgICAgICAgIHNpLk0zUDEgPSB7QWN0aXZlID0gZmFsc2V9CiAgICAg
>>"%B64%" echo ICAgICAgIExPRygncnJfcmlnOiBzdHViYmVkIFNjZW5hcmlvSW5mby5NM1AxJykKICAgICAgICBlbmQKICAgICAgICBpZiBzaS5NaXNzaW9uTnVtYmVyIH49
>>"%B64%" echo IGV4cGVjdE1OIHRoZW4KICAgICAgICAgICAgTE9HKCdycl9yaWc6IGZvcmNpbmcgTWlzc2lvbk51bWJlciAnLCB0b3N0cmluZyhzaS5NaXNzaW9uTnVtYmVy
>>"%B64%" echo KSwgJyAtPiAnLCBleHBlY3RNTiwgJyBiZWZvcmUgJywgbmFtZSkKICAgICAgICAgICAgc2kuTWlzc2lvbk51bWJlciA9IGV4cGVjdE1OCiAgICAgICAgZW5k
>>"%B64%" echo CiAgICBlbHNlCiAgICAgICAgTE9HKCdycl9yaWc6IFdBUk5JTkcgU2NlbmFyaW9JbmZvIG1pc3NpbmcgYmVmb3JlICcsIG5hbWUpCiAgICBlbmQKICAgIGxv
>>"%B64%" echo Y2FsIG9rLCBlcnIgPSBwY2FsbChmbikKICAgIExPRygncnJfcmlnOiBjYWxsZWQgJywgbmFtZSwgJyBvaz0nLCBvaywgJyBlcnI9JywgdG9zdHJpbmcoZXJy
>>"%B64%" echo KSkKICAgIHJldHVybiBvawplbmQKCkZvcmtUaHJlYWQoZnVuY3Rpb24oKQogICAgV2FpdFRpY2tzKDEwKQogICAgTE9HKCdycl9yaWc6IHY2IHN0YXJ0ZWQg
>>"%B64%" echo YXQgdGljayAnLCBHZXRHYW1lVGljaygpKQogICAgUHJvYmVMb2coJ2luaXRpYWwgcHJvYmUnKQoKICAgIGxvY2FsIHN0YWdlID0gMCAtLSAwOiBuZWVkIFBh
>>"%B64%" echo cnQyc3RhcnQsIDE6IFBhcnQzc3RhcnQsIDI6IFBhcnQ0c3RhcnQsIDM6IGRvbmUKICAgIGxvY2FsIG5leHRDYWxsVGljayA9IDAKICAgIGxvY2FsIHRyaWVk
>>"%B64%" echo RG9maWxlID0gZmFsc2UKICAgIGxvY2FsIHBhcnQ0TG9nZ2VkID0gZmFsc2UKICAgIGxvY2FsIGxhc3RQcm9iZUxvZyA9IC0xMDAwMDAKCiAgICB3aGlsZSB0
>>"%B64%" echo cnVlIGRvCiAgICAgICAgbG9jYWwgb2ssIGVyciA9IHBjYWxsKGZ1bmN0aW9uKCkKICAgICAgICAgICAgbG9jYWwgdGljayA9IEdldEdhbWVUaWNrKCkKICAg
>>"%B64%" echo ICAgICAgICAgUHJvdGVjdFBsYXllcigpCgogICAgICAgICAgICBsb2NhbCBzaSA9IEdldFNJKCkKICAgICAgICAgICAgbG9jYWwgbW4gPSAtMQogICAgICAg
>>"%B64%" echo ICAgICBpZiBzaSB0aGVuCiAgICAgICAgICAgICAgICBtbiA9IHNpLk1pc3Npb25OdW1iZXIgb3IgLTEKICAgICAgICAgICAgZW5kCgogICAgICAgICAgICBp
>>"%B64%" echo ZiBzdGFnZSA8IDMgYW5kIHRpY2sgPj0gbmV4dENhbGxUaWNrIHRoZW4KICAgICAgICAgICAgICAgIGxvY2FsIG5hbWVzID0geydQYXJ0MnN0YXJ0JywgJ1Bh
>>"%B64%" echo cnQzc3RhcnQnLCAnUGFydDRzdGFydCd9CiAgICAgICAgICAgICAgICBsb2NhbCBleHBlY3QgPSB7MSwgMiwgM30KICAgICAgICAgICAgICAgIGlmIENhbGxQ
>>"%B64%" echo aGFzZShuYW1lc1tzdGFnZSArIDFdLCBleHBlY3Rbc3RhZ2UgKyAxXSkgdGhlbgogICAgICAgICAgICAgICAgICAgIHN0YWdlID0gc3RhZ2UgKyAxCiAgICAg
>>"%B64%" echo ICAgICAgICAgICAgICAgbmV4dENhbGxUaWNrID0gdGljayArIDgwMAogICAgICAgICAgICAgICAgZWxzZWlmIG5vdCB0cmllZERvZmlsZSBhbmQgdGljayA+
>>"%B64%" echo PSAxMDAwIHRoZW4KICAgICAgICAgICAgICAgICAgICB0cmllZERvZmlsZSA9IHRydWUKICAgICAgICAgICAgICAgICAgICBsb2NhbCBkZiA9IHJhd2dldChf
>>"%B64%" echo RywgJ2RvZmlsZScpCiAgICAgICAgICAgICAgICAgICAgaWYgdHlwZShkZikgPT0gJ2Z1bmN0aW9uJyB0aGVuCiAgICAgICAgICAgICAgICAgICAgICAgIGxv
>>"%B64%" echo Y2FsIGRvaywgZGVyciA9IHBjYWxsKGRmLCBTQ1JJUFRfUEFUSCkKICAgICAgICAgICAgICAgICAgICAgICAgTE9HKCdycl9yaWc6IGRvZmlsZSBmYWxsYmFj
>>"%B64%" echo ayBvaz0nLCBkb2ssICcgZXJyPScsIHRvc3RyaW5nKGRlcnIpKQogICAgICAgICAgICAgICAgICAgIGVsc2UKICAgICAgICAgICAgICAgICAgICAgICAgTE9H
>>"%B64%" echo KCdycl9yaWc6IGRvZmlsZSBpcyBub3QgYSBmdW5jdGlvbiAodHlwZT0nLCB0eXBlKGRmKSwgJyknKQogICAgICAgICAgICAgICAgICAgIGVuZAogICAgICAg
>>"%B64%" echo ICAgICAgICAgICAgIFByb2JlTG9nKCdhZnRlciBkb2ZpbGUnKQogICAgICAgICAgICAgICAgZW5kCiAgICAgICAgICAgIGVuZAoKICAgICAgICAgICAgaWYg
>>"%B64%" echo bW4gPT0gNCBhbmQgbm90IHBhcnQ0TG9nZ2VkIHRoZW4KICAgICAgICAgICAgICAgIHBhcnQ0TG9nZ2VkID0gdHJ1ZQogICAgICAgICAgICAgICAgTE9HKCdy
>>"%B64%" echo cl9yaWc6IFBhcnQgNCAobGFzdCBleHBhbnNpb24pIHJlYWNoZWQgYXQgdGljayAnLCB0aWNrKQogICAgICAgICAgICBlbmQKCiAgICAgICAgICAgIGlmIHRp
>>"%B64%" echo Y2sgLSBsYXN0UHJvYmVMb2cgPj0gMTAwMCB0aGVuCiAgICAgICAgICAgICAgICBsYXN0UHJvYmVMb2cgPSB0aWNrCiAgICAgICAgICAgICAgICBMT0coJ3Jy
>>"%B64%" echo X3JpZzogdGljayAnLCB0aWNrLCAnIHN0YWdlPScsIHN0YWdlLCAnIE1pc3Npb25OdW1iZXI9JywgbW4pCiAgICAgICAgICAgICAgICBpZiBzdGFnZSA8IDMg
>>"%B64%" echo dGhlbgogICAgICAgICAgICAgICAgICAgIFByb2JlTG9nKCdwcm9iZScpCiAgICAgICAgICAgICAgICBlbmQKICAgICAgICAgICAgZW5kCiAgICAgICAgZW5k
>>"%B64%" echo KQogICAgICAgIGlmIG5vdCBvayB0aGVuCiAgICAgICAgICAgIExPRygncnJfcmlnOiBwb2xsIGVycm9yOiAnLCB0b3N0cmluZyhlcnIpKQogICAgICAgIGVu
>>"%B64%" echo ZAogICAgICAgIFdhaXRUaWNrcygxMDApCiAgICBlbmQKZW5kKQo=

powershell -NoProfile -Command "[IO.File]::WriteAllBytes('%RIG%', [Convert]::FromBase64String((Get-Content '%B64%' -Raw)))"
del "%B64%" >nul 2>&1
echo.
if not exist "%RIG%" (
    echo ERROR: could not create rr_rig.lua in this folder.
    echo Is the folder writable? Try running as administrator.
    pause
    exit /b 1
)
findstr /c:"rr_rig: v6 started" "%RIG%" >nul
if errorlevel 1 (
    echo ERROR: generated rr_rig.lua is broken - v6 marker not found.
    echo Send a screenshot of this window.
    pause
    exit /b 1
)
for %%F in ("%RIG%") do echo Rig OK: %%~zF bytes, v6 marker found.
findstr /c:"rr_rig: v6 started" "%RIG%"
echo.

echo Map       : %MAP%
echo Ticks     : %TICKS%   Difficulty: Hard   Mods: none
echo Log       : %~dp0rr_run.log
echo Progress is in rr_run.log - search for rr_rig: and stage ms/tick.
echo The mission runs unattended. Do not close this window.
echo.

"%EXE%" --headless --map %MAP% --difficulty %DIFFICULTY% --script "%RIG%" --ticks %TICKS% --seed %SEED% --log "%~dp0rr_run.log"

echo.
echo === tail: rig progress + stage lines ===
powershell -NoProfile -Command "Get-Content '%~dp0rr_run.log' -Tail 600 | Select-String 'stage ms/tick|rr_rig' | Select-Object -Last 16"
echo.
echo Send back rr_run.log. Best markers: Env= table, called Part4start
echo ok= true, Part 4 reached, then the stage ms/tick lines after it.
pause
