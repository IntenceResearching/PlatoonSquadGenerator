@echo off
setlocal
title RR LATE TEST v4 - rts-core-engine 0.5.8, vanilla map, no mods
cd /d "%~dp0"

rem =====================================================================
rem SINGLE FILE. Copy ONLY this .cmd into the ENGINE folder - the folder
rem that contains rts-core-engine.exe. On every run it regenerates
rem rr_rig.lua next to itself (base64 embedded below), so no stale rig
rem can ever be used. Rig source: research-red-revenge/rts-bench/rr_rig.lua
rem
rem Vanilla vault Red Revenge, Hard, headless, no mods. The rig keeps the
rem idle player alive, probes for the mission phase functions with rawget
rem (direct global reads error in this engine) and calls Part2start ->
rem Part3start -> Part4start, because NIS cinematics park forever
rem headless and the mission would otherwise never leave Part 1.
rem 20000 ticks total, backend almost all of it Part 4.
rem =====================================================================

set TICKS=20000
set DIFFICULTY=3
set SEED=7
set RIG=%~dp0rr_rig.lua
set B64=%~dp0rr_rig.b64
set MAP=/maps/faf_coop_operation_red_revenge.v0002/faf_coop_operation_red_revenge_scenario.lua

echo ============================================================
echo *** RR LATE TEST v4 - build 2026-12-29 ***
echo If rr_run.log says v3 started, an OLD cmd copy was launched.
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
    echo Fix: copy THIS rr_late.cmd INTO the folder that contains
    echo rts-core-engine.exe, then run it again from there.
    echo.
    pause
    exit /b 1
)
echo Engine exe found: %EXE%

rem --- regenerate rr_rig.lua from embedded base64: pure base64 lines only
>"%B64%" echo LS0gcnJfcmlnLmx1YSB2NDogZmFzdC1mb3J3YXJkIHJpZyBmb3IgdGhlIFJlZCBSZXZlbmdlIGxhdGUtbWlzc2lvbiBsb2FkIHRlc3QuCi0tIExvYWRlZCBi
>>"%B64%" echo eSB0aGUgZW5naW5lIHZpYSAtLXNjcmlwdCAoc2ltLCBhZnRlciBCZWdpblNlc3Npb24pLgotLQotLSBXaHkgdjQgKGZyb20gdGhlIDIwMjYtMTItMjkgcnVu
>>"%B64%" echo cyBvbiBydHMtY29yZS1lbmdpbmUgMC41LjggaGVhZGxlc3MpOgotLSAgICogSW50cm9QMSBwYXJrcyBpbnNpZGUgQ2luZW1hdGljcy5FbnRlck5JU01vZGUo
>>"%B64%" echo KTogaGVhZGxlc3MgaGFzIG5vIFVJCi0tICAgICB0byByZWxlYXNlIHRoZSBOSVMsIHNvIE1pc3Npb25QMS9vYmplY3RpdmVzIGFyZSBuZXZlciBjcmVhdGVk
>>"%B64%" echo IGFuZAotLSAgICAgdGhlIG1pc3Npb24gbmV2ZXIgbGVhdmVzIFBhcnQgMSBvbiBpdHMgb3duLgotLSAgICogdjMgZGllZCBpbnN0YW50bHk6IHJlYWRpbmcg
>>"%B64%" echo YSBtaXNzaW5nIGdsb2JhbCAodHlwZShQYXJ0MnN0YXJ0KSkKLS0gICAgIHJhaXNlcyAiYWNjZXNzIHRvIG5vbmV4aXN0ZW50IGdsb2JhbCB2YXJpYWJsZSIg
>>"%B64%" echo aW4gdGhpcyBlbmdpbmUKLS0gICAgIChzdHJpY3QgX0cgbWV0YXRhYmxlLCAvbHVhL3N5c3RlbS9jb25maWcubHVhOjU4KSwga2lsbGluZyB0aGUgcmlnCi0t
>>"%B64%" echo ICAgICB0aHJlYWQgYmVmb3JlIGl0cyBwY2FsbC1ndWFyZGVkIGNvZGUgZXZlciByYW4uIE1pc3Npb24tc2NyaXB0Ci0tICAgICBnbG9iYWxzIGFyZSBub3Qg
>>"%B64%" echo dmlzaWJsZSBpbiB0aGUgcmlnIGVudiBhdCB0aWNrIDEwIGVpdGhlci4KLS0gdjQgdGhlcmVmb3JlIHByb2JlcyBnbG9iYWxzIHdpdGggcmF3Z2V0IChuZXZl
>>"%B64%" echo ciBlcnJvcnMpLCBwb2xscyBldmVyeQotLSAxMDAgdGlja3MsIGNhbGxzIFBhcnQyc3RhcnQgLT4gUGFydDNzdGFydCAtPiBQYXJ0NHN0YXJ0IHdpdGggOCBz
>>"%B64%" echo IGdhcHMKLS0gb25jZSB0aGV5IGFwcGVhciwgYW5kIGZhbGxzIGJhY2sgdG8gaW1wb3J0LCB0aGVuIGRvZmlsZSwgb2YgdGhlCi0tIG1pc3Npb24gc2NyaXB0
>>"%B64%" echo IChvbmNlIGVhY2gpIGlmIHRoZXkgbmV2ZXIgZG8uIFRoZSB3aG9sZSBwb2xsIGJvZHkgaXMKLS0gcGNhbGwtd3JhcHBlZCBzbyBubyBzaW5nbGUgZXJyb3Ig
>>"%B64%" echo Y2FuIGtpbGwgdGhlIHJpZyB0aHJlYWQuCi0tIEludHJvUDIgZGVyZWZlcmVuY2VzIFNjZW5hcmlvSW5mby5NM1AxLkFjdGl2ZSB1bmd1YXJkZWQ7IHRoZSBy
>>"%B64%" echo ZWFsCi0tIG9iamVjdGl2ZSBpcyBjcmVhdGVkIG9ubHkgYnkgUDFTZWxmRGVzdHJ1Y3QsIHVucmVhY2hhYmxlIHdoaWxlCi0tIEludHJvUDEgaXMgcGFya2Vk
>>"%B64%" echo LCBzbyB0aGUgcmlnIHN0dWJzIGl0IGluYWN0aXZlLgotLSBLbm93biBsb3NzOiBpZiBEaWFsb2d1ZS9OSVMgcGFya3MgaW5zaWRlIGFuIGludHJvLCBjb2Rl
>>"%B64%" echo IGFmdGVyIGl0Ci0tIChzb21lIGJhc2Ugc3Bhd25zIGluIEludHJvUDIvUDMsIFA0SW50YXR0YWNrcyB3YXZlcywgQ2hlYXRJbmNvbWUKLS0gYnVmZiByZWZy
>>"%B64%" echo ZXNoZXMpIHN0YXlzIHVucmVhY2hhYmxlLiBJbnRyb1A0IHNwYXducyBpdHMgYmFzZXMgYmVmb3JlCi0tIGl0cyBEaWFsb2d1ZSwgc28gdGhlIFBhcnQgNCBs
>>"%B64%" echo b2FkIG1lYXN1cmVkIGlzIHJlYWwsIHNsaWdodGx5IGxvdy4KCmxvY2FsIFNDUklQVF9QQVRIID0gJy9tYXBzL2ZhZl9jb29wX29wZXJhdGlvbl9yZWRfcmV2
>>"%B64%" echo ZW5nZS52MDAwMi9mYWZfY29vcF9vcGVyYXRpb25fcmVkX3JldmVuZ2Vfc2NyaXB0Lmx1YScKbG9jYWwgU0kgPSByYXdnZXQoX0csICdTY2VuYXJpb0luZm8n
>>"%B64%" echo KQoKbG9jYWwgZnVuY3Rpb24gUGxheWVyQnJhaW4oKQogICAgZm9yIF8sIGJyYWluIGluIEFybXlCcmFpbnMgZG8KICAgICAgICBpZiBicmFpbi5IdW1hbiB0
>>"%B64%" echo aGVuCiAgICAgICAgICAgIHJldHVybiBicmFpbgogICAgICAgIGVuZAogICAgZW5kCiAgICByZXR1cm4gbmlsCmVuZAoKbG9jYWwgZnVuY3Rpb24gUHJvdGVj
>>"%B64%" echo dFBsYXllcigpCiAgICBsb2NhbCBicmFpbiA9IFBsYXllckJyYWluKCkKICAgIGlmIG5vdCBicmFpbiB0aGVuCiAgICAgICAgcmV0dXJuCiAgICBlbmQKICAg
>>"%B64%" echo IGZvciBfLCB1IGluIGlwYWlycyhicmFpbjpHZXRMaXN0T2ZVbml0cyhjYXRlZ29yaWVzLkNPTU1BTkQsIGZhbHNlKSBvciB7fSkgZG8KICAgICAgICB1LkNh
>>"%B64%" echo bkJlS2lsbGVkID0gZmFsc2UKICAgICAgICB1LkNhblRha2VEYW1hZ2UgPSBmYWxzZQogICAgZW5kCmVuZAoKbG9jYWwgZnVuY3Rpb24gUHJvYmUobmFtZSkK
>>"%B64%" echo ICAgIHJldHVybiByYXdnZXQoX0csIG5hbWUpCmVuZAoKbG9jYWwgZnVuY3Rpb24gUHJvYmVMb2codGFnKQogICAgTE9HKCdycl9yaWc6ICcsIHRhZywKICAg
>>"%B64%" echo ICAgICAnIFBhcnQyc3RhcnQ9JywgdHlwZShQcm9iZSgnUGFydDJzdGFydCcpKSwKICAgICAgICAnIFBhcnQzc3RhcnQ9JywgdHlwZShQcm9iZSgnUGFydDNz
>>"%B64%" echo dGFydCcpKSwKICAgICAgICAnIFBhcnQ0c3RhcnQ9JywgdHlwZShQcm9iZSgnUGFydDRzdGFydCcpKSwKICAgICAgICAnIEludHJvUDQ9JywgdHlwZShQcm9i
>>"%B64%" echo ZSgnSW50cm9QNCcpKSkKZW5kCgpsb2NhbCBmdW5jdGlvbiBDYWxsUGhhc2UobmFtZSkKICAgIGxvY2FsIGZuID0gUHJvYmUobmFtZSkKICAgIGlmIHR5cGUo
>>"%B64%" echo Zm4pIH49ICdmdW5jdGlvbicgdGhlbgogICAgICAgIExPRygncnJfcmlnOiAnLCBuYW1lLCAnIG5vdCBhdmFpbGFibGUgeWV0ICh0eXBlPScsIHR5cGUoZm4p
>>"%B64%" echo LCAnKScpCiAgICAgICAgcmV0dXJuIGZhbHNlCiAgICBlbmQKICAgIGxvY2FsIG9rLCBlcnIgPSBwY2FsbChmbikKICAgIExPRygncnJfcmlnOiBjYWxsZWQg
>>"%B64%" echo JywgbmFtZSwgJyBvaz0nLCBvaywgJyBlcnI9JywgdG9zdHJpbmcoZXJyKSkKICAgIHJldHVybiBvawplbmQKCkZvcmtUaHJlYWQoZnVuY3Rpb24oKQogICAg
>>"%B64%" echo V2FpdFRpY2tzKDEwKQogICAgTE9HKCdycl9yaWc6IHY0IHN0YXJ0ZWQgYXQgdGljayAnLCBHZXRHYW1lVGljaygpKQogICAgUHJvYmVMb2coJ2luaXRpYWwg
>>"%B64%" echo cHJvYmUnKQoKICAgIGlmIFNJIGFuZCBub3QgU0kuTTNQMSB0aGVuCiAgICAgICAgU0kuTTNQMSA9IHtBY3RpdmUgPSBmYWxzZX0KICAgICAgICBMT0coJ3Jy
>>"%B64%" echo X3JpZzogc3R1YmJlZCBTY2VuYXJpb0luZm8uTTNQMScpCiAgICBlbmQKCiAgICBsb2NhbCBzdGFnZSA9IDAgLS0gMDogbmVlZCBQYXJ0MnN0YXJ0LCAxOiBQ
>>"%B64%" echo YXJ0M3N0YXJ0LCAyOiBQYXJ0NHN0YXJ0LCAzOiBkb25lCiAgICBsb2NhbCBuZXh0Q2FsbFRpY2sgPSAwCiAgICBsb2NhbCB0cmllZEltcG9ydCA9IGZhbHNl
>>"%B64%" echo CiAgICBsb2NhbCB0cmllZERvZmlsZSA9IGZhbHNlCiAgICBsb2NhbCBwYXJ0NExvZ2dlZCA9IGZhbHNlCiAgICBsb2NhbCBsYXN0UHJvYmVMb2cgPSAtMTAw
>>"%B64%" echo MDAwCgogICAgd2hpbGUgdHJ1ZSBkbwogICAgICAgIGxvY2FsIG9rLCBlcnIgPSBwY2FsbChmdW5jdGlvbigpCiAgICAgICAgICAgIGxvY2FsIHRpY2sgPSBH
>>"%B64%" echo ZXRHYW1lVGljaygpCiAgICAgICAgICAgIFByb3RlY3RQbGF5ZXIoKQoKICAgICAgICAgICAgaWYgbm90IFNJIHRoZW4KICAgICAgICAgICAgICAgIFNJID0g
>>"%B64%" echo cmF3Z2V0KF9HLCAnU2NlbmFyaW9JbmZvJykKICAgICAgICAgICAgZW5kCiAgICAgICAgICAgIGxvY2FsIG1uID0gLTEKICAgICAgICAgICAgaWYgU0kgdGhl
>>"%B64%" echo bgogICAgICAgICAgICAgICAgbW4gPSBTSS5NaXNzaW9uTnVtYmVyIG9yIC0xCiAgICAgICAgICAgIGVuZAoKICAgICAgICAgICAgaWYgc3RhZ2UgPCAzIGFu
>>"%B64%" echo ZCB0aWNrID49IG5leHRDYWxsVGljayB0aGVuCiAgICAgICAgICAgICAgICBsb2NhbCBuYW1lcyA9IHsnUGFydDJzdGFydCcsICdQYXJ0M3N0YXJ0JywgJ1Bh
>>"%B64%" echo cnQ0c3RhcnQnfQogICAgICAgICAgICAgICAgaWYgQ2FsbFBoYXNlKG5hbWVzW3N0YWdlICsgMV0pIHRoZW4KICAgICAgICAgICAgICAgICAgICBzdGFnZSA9
>>"%B64%" echo IHN0YWdlICsgMQogICAgICAgICAgICAgICAgICAgIG5leHRDYWxsVGljayA9IHRpY2sgKyA4MDAKICAgICAgICAgICAgICAgIGVsc2VpZiBub3QgdHJpZWRJ
>>"%B64%" echo bXBvcnQgYW5kIHRpY2sgPj0gMjAwMCB0aGVuCiAgICAgICAgICAgICAgICAgICAgdHJpZWRJbXBvcnQgPSB0cnVlCiAgICAgICAgICAgICAgICAgICAgbG9j
>>"%B64%" echo YWwgaW1wID0gUHJvYmUoJ2ltcG9ydCcpCiAgICAgICAgICAgICAgICAgICAgaWYgdHlwZShpbXApID09ICdmdW5jdGlvbicgdGhlbgogICAgICAgICAgICAg
>>"%B64%" echo ICAgICAgICAgICBsb2NhbCBpb2ssIGllcnIgPSBwY2FsbChpbXAsIFNDUklQVF9QQVRIKQogICAgICAgICAgICAgICAgICAgICAgICBMT0coJ3JyX3JpZzog
>>"%B64%" echo aW1wb3J0IGZhbGxiYWNrIG9rPScsIGlvaywgJyBlcnI9JywgdG9zdHJpbmcoaWVycikpCiAgICAgICAgICAgICAgICAgICAgZWxzZQogICAgICAgICAgICAg
>>"%B64%" echo ICAgICAgICAgICBMT0coJ3JyX3JpZzogaW1wb3J0IGlzIG5vdCBhIGZ1bmN0aW9uICh0eXBlPScsIHR5cGUoaW1wKSwgJyknKQogICAgICAgICAgICAgICAg
>>"%B64%" echo ICAgIGVuZAogICAgICAgICAgICAgICAgICAgIFByb2JlTG9nKCdhZnRlciBpbXBvcnQnKQogICAgICAgICAgICAgICAgZWxzZWlmIHRyaWVkSW1wb3J0IGFu
>>"%B64%" echo ZCBub3QgdHJpZWREb2ZpbGUgYW5kIHRpY2sgPj0gMzAwMCB0aGVuCiAgICAgICAgICAgICAgICAgICAgdHJpZWREb2ZpbGUgPSB0cnVlCiAgICAgICAgICAg
>>"%B64%" echo ICAgICAgICAgbG9jYWwgZGYgPSBQcm9iZSgnZG9maWxlJykKICAgICAgICAgICAgICAgICAgICBpZiB0eXBlKGRmKSA9PSAnZnVuY3Rpb24nIHRoZW4KICAg
>>"%B64%" echo ICAgICAgICAgICAgICAgICAgICAgbG9jYWwgZG9rLCBkZXJyID0gcGNhbGwoZGYsIFNDUklQVF9QQVRIKQogICAgICAgICAgICAgICAgICAgICAgICBMT0co
>>"%B64%" echo J3JyX3JpZzogZG9maWxlIGZhbGxiYWNrIG9rPScsIGRvaywgJyBlcnI9JywgdG9zdHJpbmcoZGVycikpCiAgICAgICAgICAgICAgICAgICAgZWxzZQogICAg
>>"%B64%" echo ICAgICAgICAgICAgICAgICAgICBMT0coJ3JyX3JpZzogZG9maWxlIGlzIG5vdCBhIGZ1bmN0aW9uICh0eXBlPScsIHR5cGUoZGYpLCAnKScpCiAgICAgICAg
>>"%B64%" echo ICAgICAgICAgICAgZW5kCiAgICAgICAgICAgICAgICAgICAgUHJvYmVMb2coJ2FmdGVyIGRvZmlsZScpCiAgICAgICAgICAgICAgICBlbmQKICAgICAgICAg
>>"%B64%" echo ICAgZW5kCgogICAgICAgICAgICBpZiBtbiA9PSA0IGFuZCBub3QgcGFydDRMb2dnZWQgdGhlbgogICAgICAgICAgICAgICAgcGFydDRMb2dnZWQgPSB0cnVl
>>"%B64%" echo CiAgICAgICAgICAgICAgICBMT0coJ3JyX3JpZzogUGFydCA0IChsYXN0IGV4cGFuc2lvbikgcmVhY2hlZCBhdCB0aWNrICcsIHRpY2spCiAgICAgICAgICAg
>>"%B64%" echo IGVuZAoKICAgICAgICAgICAgaWYgdGljayAtIGxhc3RQcm9iZUxvZyA+PSAxMDAwIHRoZW4KICAgICAgICAgICAgICAgIGxhc3RQcm9iZUxvZyA9IHRpY2sK
>>"%B64%" echo ICAgICAgICAgICAgICAgIExPRygncnJfcmlnOiB0aWNrICcsIHRpY2ssICcgc3RhZ2U9Jywgc3RhZ2UsICcgTWlzc2lvbk51bWJlcj0nLCBtbikKICAgICAg
>>"%B64%" echo ICAgICAgICAgIGlmIHN0YWdlIDwgMyB0aGVuCiAgICAgICAgICAgICAgICAgICAgUHJvYmVMb2coJ3Byb2JlJykKICAgICAgICAgICAgICAgIGVuZAogICAg
>>"%B64%" echo ICAgICAgICBlbmQKICAgICAgICBlbmQpCiAgICAgICAgaWYgbm90IG9rIHRoZW4KICAgICAgICAgICAgTE9HKCdycl9yaWc6IHBvbGwgZXJyb3I6ICcsIHRv
>>"%B64%" echo c3RyaW5nKGVycikpCiAgICAgICAgZW5kCiAgICAgICAgV2FpdFRpY2tzKDEwMCkKICAgIGVuZAplbmQpCg==

powershell -NoProfile -Command "[IO.File]::WriteAllBytes('%RIG%', [Convert]::FromBase64String((Get-Content '%B64%' -Raw)))"
del "%B64%" >nul 2>&1
echo.
if not exist "%RIG%" (
    echo ERROR: could not create rr_rig.lua in this folder.
    echo Is the folder writable? Try running as administrator.
    pause
    exit /b 1
)
findstr /c:"rr_rig: v4 started" "%RIG%" >nul
if errorlevel 1 (
    echo ERROR: generated rr_rig.lua is broken - v4 marker not found.
    echo Send a screenshot of this window.
    pause
    exit /b 1
)
for %%F in ("%RIG%") do echo Rig OK: %%~zF bytes, v4 marker found.
findstr /c:"rr_rig: v4 started" "%RIG%"
echo.

echo Map       : %MAP%
echo Ticks     : %TICKS%   Difficulty: Hard   Mods: none
echo Log       : %~dp0rr_run.log
echo.
echo Progress is in rr_run.log - search for rr_rig: and stage ms/tick.
echo The mission runs unattended. Do not close this window.
echo.

"%EXE%" --headless --map %MAP% --difficulty %DIFFICULTY% --script "%RIG%" --ticks %TICKS% --seed %SEED% --log "%~dp0rr_run.log"

echo.
echo === tail: rig progress + stage lines ===
powershell -NoProfile -Command "Get-Content '%~dp0rr_run.log' -Tail 600 | Select-String 'stage ms/tick|rr_rig' | Select-Object -Last 16"
echo.
echo Send back rr_run.log. Best markers: called Part4start ok= true,
echo then Part 4 reached, then the stage ms/tick lines after it.
pause
