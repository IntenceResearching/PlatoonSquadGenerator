@echo off
setlocal
title RR LATE TEST v5 - rts-core-engine 0.5.8, vanilla map, no mods
cd /d "%~dp0"

rem =====================================================================
rem SINGLE FILE. Copy ONLY this .cmd into the ENGINE folder - the folder
rem that contains rts-core-engine.exe. On every run it regenerates
rem rr_rig.lua next to itself (base64 embedded below), so no stale rig
rem can ever be used. Rig source: research-red-revenge/rts-bench/rr_rig.lua
rem
rem Vanilla vault Red Revenge, Hard, headless, no mods. The rig keeps the
rem idle player alive, loads the mission phase functions via dofile,
rem forces MissionNumber and calls Part2start -> Part3start ->
rem Part4start, because NIS cinematics park forever headless and the
rem mission would otherwise never leave Part 1.
rem 20000 ticks total, backend almost all of it Part 4.
rem =====================================================================

set TICKS=20000
set DIFFICULTY=3
set SEED=7
set RIG=%~dp0rr_rig.lua
set B64=%~dp0rr_rig.b64
set MAP=/maps/faf_coop_operation_red_revenge.v0002/faf_coop_operation_red_revenge_scenario.lua

echo ============================================================
echo *** RR LATE TEST v5 - build 2026-12-29 ***
echo If rr_run.log says v4 or v3 started, an OLD cmd copy was launched.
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
    echo Fix: copy THIS rr_late_v5.cmd INTO the folder that contains
    echo rts-core-engine.exe, then run it again from there.
    echo.
    pause
    exit /b 1
)
echo Engine exe found: %EXE%

rem --- regenerate rr_rig.lua from embedded base64: pure base64 lines only
>"%B64%" echo LS0gcnJfcmlnLmx1YSB2NTogZmFzdC1mb3J3YXJkIHJpZyBmb3IgdGhlIFJlZCBSZXZlbmdlIGxhdGUtbWlzc2lvbiBsb2FkIHRlc3QuCi0tIExvYWRlZCBi
>>"%B64%" echo eSB0aGUgZW5naW5lIHZpYSAtLXNjcmlwdCAoc2ltLCBhZnRlciBCZWdpblNlc3Npb24pLgotLQotLSBGaW5kaW5ncyBmcm9tIHRoZSAyMDI2LTEyLTI5IHJ1
>>"%B64%" echo bnMgb24gcnRzLWNvcmUtZW5naW5lIDAuNS44IGhlYWRsZXNzOgotLSAgICogSW50cm9QMSBwYXJrcyBpbnNpZGUgQ2luZW1hdGljcy5FbnRlck5JU01vZGUo
>>"%B64%" echo KTogaGVhZGxlc3MgaGFzIG5vIFVJCi0tICAgICB0byByZWxlYXNlIHRoZSBOSVMsIHNvIE1pc3Npb25QMS9vYmplY3RpdmVzIGFyZSBuZXZlciBjcmVhdGVk
>>"%B64%" echo IGFuZAotLSAgICAgdGhlIG1pc3Npb24gbmV2ZXIgbGVhdmVzIFBhcnQgMSBvbiBpdHMgb3duLgotLSAgICogUmVhZGluZyBhIG1pc3NpbmcgZ2xvYmFsICh0
>>"%B64%" echo eXBlKFBhcnQyc3RhcnQpKSByYWlzZXMgImFjY2VzcyB0bwotLSAgICAgbm9uZXhpc3RlbnQgZ2xvYmFsIHZhcmlhYmxlIiBpbiB0aGlzIGVuZ2luZSAoc3Ry
>>"%B64%" echo aWN0IF9HIG1ldGF0YWJsZSwKLS0gICAgIC9sdWEvc3lzdGVtL2NvbmZpZy5sdWE6NTgpLiBQcm9iZSB3aXRoIHJhd2dldCBvbmx5LgotLSAgICogTWlzc2lv
>>"%B64%" echo bi1zY3JpcHQgZ2xvYmFscyBhcmUgbm90IGluIHRoZSByaWcgZW52LCBhbmQgcmlnIGVudiBoYXMgaXRzCi0tICAgICBvd24gcHJlLXNlc3Npb24gU2NlbmFy
>>"%B64%" echo aW9JbmZvOiBhdCBjaHVuayBsb2FkIHJhd2dldChfRywnU2NlbmFyaW9JbmZvJykKLS0gICAgIHJldHVybnMgYSBzdGFsZSB0YWJsZSB3aG9zZSBNaXNzaW9u
>>"%B64%" echo TnVtYmVyIHN0YXlzIG5pbCBmb3JldmVyLCB3aGlsZQotLSAgICAgdGhlIHJlYWwgU2NlbmFyaW9JbmZvIChNaXNzaW9uTnVtYmVyIHNldCBieSBPblBvcHVs
>>"%B64%" echo YXRlKSBpcyBzd2FwcGVkCi0tICAgICBpbnRvIF9HIGxhdGVyLiB2NCBjYWNoZWQgdGhlIHN0YWxlIHRhYmxlLCBzbyBldmVyeSBpbnRybyBndWFyZAotLSAg
>>"%B64%" echo ICAgKE1pc3Npb25OdW1iZXIgfj0gZXhwZWN0ZWQpIGZhaWxlZCBhbmQgaW50cm9zIHJldHVybmVkIGluc3RhbnRseToKLS0gICAgIGNhbGxzIG9rPXRydWUs
>>"%B64%" echo IHplcm8gYmFzZXMgc3Bhd25lZCAocnVuLTcgZW50aXR5IGN1cnZlID0gUGFydCAxKS4KLS0gICAqIGltcG9ydCgpIG9mIHRoZSBtaXNzaW9uIHNjcmlwdCBs
>>"%B64%" echo b2FkcyBpdCBpbiB0aGUgc2NlbmFyaW8gZW52IChvcgotLSAgICAgcmV0dXJucyB0aGUgY2FjaGUpIC0gdXNlbGVzcyBoZXJlLiBkb2ZpbGUoKSByZS1leGVj
>>"%B64%" echo dXRlcyBpdHMgdG9wCi0tICAgICBsZXZlbCBpbiB0aGUgcmlnIGVudiBhbmQgdGhlIHBoYXNlIGZ1bmN0aW9ucyBhcHBlYXIgaW4gcmlnIF9HLgotLSB2NSB0
>>"%B64%" echo aGVyZWZvcmU6IGZyZXNoIHJhd2dldChfRywnU2NlbmFyaW9JbmZvJykgb24gZXZlcnkgcG9sbCwgZG9maWxlCi0tIG9uY2UgYXQgdGljayAxMDAwIGlmIHN0
>>"%B64%" echo aWxsIG1pc3NpbmcsIGZvcmNlIE1pc3Npb25OdW1iZXIgdG8gdGhlCi0tIGV4cGVjdGVkIHZhbHVlIG9uIHRoZSBmcmVzaCB0YWJsZSByaWdodCBiZWZvcmUg
>>"%B64%" echo ZWFjaCBwaGFzZSBjYWxsCi0tIChiZWx0IGFuZCBicmFjZXMgZm9yIHRoZSBpbnRybyBndWFyZHMpLCBzdHViIE0zUDEgaW5hY3RpdmUsIHBvbGwKLS0gYm9k
>>"%B64%" echo eSBwY2FsbC13cmFwcGVkIHNvIG5vIHNpbmdsZSBlcnJvciBjYW4ga2lsbCB0aGUgcmlnIHRocmVhZC4KLS0gS25vd24gbG9zczogaWYgRGlhbG9ndWUvTklT
>>"%B64%" echo IHBhcmtzIGluc2lkZSBJbnRyb1AyL1AzLCB0aGVpciBiYXNlCi0tIHNwYXducyAoYWZ0ZXIgRGlhbG9ndWUpIGFuZCBjb2RlIGFmdGVyIE5JUyBibG9ja3Mg
>>"%B64%" echo KFA0SW50YXR0YWNrcwotLSB3YXZlcywgQ2hlYXRJbmNvbWUgcmVmcmVzaGVzKSBzdGF5IHVucmVhY2hhYmxlLiBJbnRyb1A0IHNwYXducyBpdHMKLS0gYmFz
>>"%B64%" echo ZXMgYmVmb3JlIGl0cyBEaWFsb2d1ZSwgc28gdGhlIFBhcnQgNCBsb2FkIG1lYXN1cmVkIGlzIHJlYWwuCgpsb2NhbCBTQ1JJUFRfUEFUSCA9ICcvbWFwcy9m
>>"%B64%" echo YWZfY29vcF9vcGVyYXRpb25fcmVkX3JldmVuZ2UudjAwMDIvZmFmX2Nvb3Bfb3BlcmF0aW9uX3JlZF9yZXZlbmdlX3NjcmlwdC5sdWEnCgpsb2NhbCBmdW5j
>>"%B64%" echo dGlvbiBHZXRTSSgpCiAgICByZXR1cm4gcmF3Z2V0KF9HLCAnU2NlbmFyaW9JbmZvJykKZW5kCgpsb2NhbCBmdW5jdGlvbiBQbGF5ZXJCcmFpbigpCiAgICBm
>>"%B64%" echo b3IgXywgYnJhaW4gaW4gQXJteUJyYWlucyBkbwogICAgICAgIGlmIGJyYWluLkh1bWFuIHRoZW4KICAgICAgICAgICAgcmV0dXJuIGJyYWluCiAgICAgICAg
>>"%B64%" echo ZW5kCiAgICBlbmQKICAgIHJldHVybiBuaWwKZW5kCgpsb2NhbCBmdW5jdGlvbiBQcm90ZWN0UGxheWVyKCkKICAgIGxvY2FsIGJyYWluID0gUGxheWVyQnJh
>>"%B64%" echo aW4oKQogICAgaWYgbm90IGJyYWluIHRoZW4KICAgICAgICByZXR1cm4KICAgIGVuZAogICAgZm9yIF8sIHUgaW4gaXBhaXJzKGJyYWluOkdldExpc3RPZlVu
>>"%B64%" echo aXRzKGNhdGVnb3JpZXMuQ09NTUFORCwgZmFsc2UpIG9yIHt9KSBkbwogICAgICAgIHUuQ2FuQmVLaWxsZWQgPSBmYWxzZQogICAgICAgIHUuQ2FuVGFrZURh
>>"%B64%" echo bWFnZSA9IGZhbHNlCiAgICBlbmQKZW5kCgpsb2NhbCBmdW5jdGlvbiBQcm9iZShuYW1lKQogICAgcmV0dXJuIHJhd2dldChfRywgbmFtZSkKZW5kCgpsb2Nh
>>"%B64%" echo bCBmdW5jdGlvbiBQcm9iZUxvZyh0YWcpCiAgICBMT0coJ3JyX3JpZzogJywgdGFnLAogICAgICAgICcgUGFydDJzdGFydD0nLCB0eXBlKFByb2JlKCdQYXJ0
>>"%B64%" echo MnN0YXJ0JykpLAogICAgICAgICcgUGFydDNzdGFydD0nLCB0eXBlKFByb2JlKCdQYXJ0M3N0YXJ0JykpLAogICAgICAgICcgUGFydDRzdGFydD0nLCB0eXBl
>>"%B64%" echo KFByb2JlKCdQYXJ0NHN0YXJ0JykpLAogICAgICAgICcgSW50cm9QND0nLCB0eXBlKFByb2JlKCdJbnRyb1A0JykpKQplbmQKCmxvY2FsIGZ1bmN0aW9uIENh
>>"%B64%" echo bGxQaGFzZShuYW1lLCBleHBlY3RNTikKICAgIGxvY2FsIGZuID0gUHJvYmUobmFtZSkKICAgIGlmIHR5cGUoZm4pIH49ICdmdW5jdGlvbicgdGhlbgogICAg
>>"%B64%" echo ICAgIExPRygncnJfcmlnOiAnLCBuYW1lLCAnIG5vdCBhdmFpbGFibGUgeWV0ICh0eXBlPScsIHR5cGUoZm4pLCAnKScpCiAgICAgICAgcmV0dXJuIGZhbHNl
>>"%B64%" echo CiAgICBlbmQKICAgIGxvY2FsIHNpID0gR2V0U0koKQogICAgaWYgc2kgdGhlbgogICAgICAgIGlmIG5hbWUgPT0gJ1BhcnQyc3RhcnQnIGFuZCBub3Qgc2ku
>>"%B64%" echo TTNQMSB0aGVuCiAgICAgICAgICAgIHNpLk0zUDEgPSB7QWN0aXZlID0gZmFsc2V9CiAgICAgICAgICAgIExPRygncnJfcmlnOiBzdHViYmVkIFNjZW5hcmlv
>>"%B64%" echo SW5mby5NM1AxIG9uIGZyZXNoIHRhYmxlJykKICAgICAgICBlbmQKICAgICAgICBpZiBzaS5NaXNzaW9uTnVtYmVyIH49IGV4cGVjdE1OIHRoZW4KICAgICAg
>>"%B64%" echo ICAgICAgTE9HKCdycl9yaWc6IGZvcmNpbmcgTWlzc2lvbk51bWJlciAnLCB0b3N0cmluZyhzaS5NaXNzaW9uTnVtYmVyKSwgJyAtPiAnLCBleHBlY3RNTiwg
>>"%B64%" echo JyBiZWZvcmUgJywgbmFtZSkKICAgICAgICAgICAgc2kuTWlzc2lvbk51bWJlciA9IGV4cGVjdE1OCiAgICAgICAgZW5kCiAgICBlbHNlCiAgICAgICAgTE9H
>>"%B64%" echo KCdycl9yaWc6IFdBUk5JTkcgU2NlbmFyaW9JbmZvIG1pc3NpbmcgYmVmb3JlICcsIG5hbWUpCiAgICBlbmQKICAgIGxvY2FsIG9rLCBlcnIgPSBwY2FsbChm
>>"%B64%" echo bikKICAgIExPRygncnJfcmlnOiBjYWxsZWQgJywgbmFtZSwgJyBvaz0nLCBvaywgJyBlcnI9JywgdG9zdHJpbmcoZXJyKSkKICAgIHJldHVybiBvawplbmQK
>>"%B64%" echo CkZvcmtUaHJlYWQoZnVuY3Rpb24oKQogICAgV2FpdFRpY2tzKDEwKQogICAgTE9HKCdycl9yaWc6IHY1IHN0YXJ0ZWQgYXQgdGljayAnLCBHZXRHYW1lVGlj
>>"%B64%" echo aygpKQogICAgUHJvYmVMb2coJ2luaXRpYWwgcHJvYmUnKQoKICAgIGxvY2FsIHN0YWdlID0gMCAtLSAwOiBuZWVkIFBhcnQyc3RhcnQsIDE6IFBhcnQzc3Rh
>>"%B64%" echo cnQsIDI6IFBhcnQ0c3RhcnQsIDM6IGRvbmUKICAgIGxvY2FsIG5leHRDYWxsVGljayA9IDAKICAgIGxvY2FsIHRyaWVkRG9maWxlID0gZmFsc2UKICAgIGxv
>>"%B64%" echo Y2FsIHBhcnQ0TG9nZ2VkID0gZmFsc2UKICAgIGxvY2FsIGxhc3RQcm9iZUxvZyA9IC0xMDAwMDAKCiAgICB3aGlsZSB0cnVlIGRvCiAgICAgICAgbG9jYWwg
>>"%B64%" echo b2ssIGVyciA9IHBjYWxsKGZ1bmN0aW9uKCkKICAgICAgICAgICAgbG9jYWwgdGljayA9IEdldEdhbWVUaWNrKCkKICAgICAgICAgICAgUHJvdGVjdFBsYXll
>>"%B64%" echo cigpCgogICAgICAgICAgICBsb2NhbCBzaSA9IEdldFNJKCkKICAgICAgICAgICAgbG9jYWwgbW4gPSAtMQogICAgICAgICAgICBpZiBzaSB0aGVuCiAgICAg
>>"%B64%" echo ICAgICAgICAgICBtbiA9IHNpLk1pc3Npb25OdW1iZXIgb3IgLTEKICAgICAgICAgICAgZW5kCgogICAgICAgICAgICBpZiBzdGFnZSA8IDMgYW5kIHRpY2sg
>>"%B64%" echo Pj0gbmV4dENhbGxUaWNrIHRoZW4KICAgICAgICAgICAgICAgIGxvY2FsIG5hbWVzID0geydQYXJ0MnN0YXJ0JywgJ1BhcnQzc3RhcnQnLCAnUGFydDRzdGFy
>>"%B64%" echo dCd9CiAgICAgICAgICAgICAgICBsb2NhbCBleHBlY3QgPSB7MSwgMiwgM30KICAgICAgICAgICAgICAgIGlmIENhbGxQaGFzZShuYW1lc1tzdGFnZSArIDFd
>>"%B64%" echo LCBleHBlY3Rbc3RhZ2UgKyAxXSkgdGhlbgogICAgICAgICAgICAgICAgICAgIHN0YWdlID0gc3RhZ2UgKyAxCiAgICAgICAgICAgICAgICAgICAgbmV4dENh
>>"%B64%" echo bGxUaWNrID0gdGljayArIDgwMAogICAgICAgICAgICAgICAgZWxzZWlmIG5vdCB0cmllZERvZmlsZSBhbmQgdGljayA+PSAxMDAwIHRoZW4KICAgICAgICAg
>>"%B64%" echo ICAgICAgICAgICB0cmllZERvZmlsZSA9IHRydWUKICAgICAgICAgICAgICAgICAgICBsb2NhbCBkZiA9IFByb2JlKCdkb2ZpbGUnKQogICAgICAgICAgICAg
>>"%B64%" echo ICAgICAgIGlmIHR5cGUoZGYpID09ICdmdW5jdGlvbicgdGhlbgogICAgICAgICAgICAgICAgICAgICAgICBsb2NhbCBkb2ssIGRlcnIgPSBwY2FsbChkZiwg
>>"%B64%" echo U0NSSVBUX1BBVEgpCiAgICAgICAgICAgICAgICAgICAgICAgIExPRygncnJfcmlnOiBkb2ZpbGUgZmFsbGJhY2sgb2s9JywgZG9rLCAnIGVycj0nLCB0b3N0
>>"%B64%" echo cmluZyhkZXJyKSkKICAgICAgICAgICAgICAgICAgICBlbHNlCiAgICAgICAgICAgICAgICAgICAgICAgIExPRygncnJfcmlnOiBkb2ZpbGUgaXMgbm90IGEg
>>"%B64%" echo ZnVuY3Rpb24gKHR5cGU9JywgdHlwZShkZiksICcpJykKICAgICAgICAgICAgICAgICAgICBlbmQKICAgICAgICAgICAgICAgICAgICBQcm9iZUxvZygnYWZ0
>>"%B64%" echo ZXIgZG9maWxlJykKICAgICAgICAgICAgICAgIGVuZAogICAgICAgICAgICBlbmQKCiAgICAgICAgICAgIGlmIG1uID09IDQgYW5kIG5vdCBwYXJ0NExvZ2dl
>>"%B64%" echo ZCB0aGVuCiAgICAgICAgICAgICAgICBwYXJ0NExvZ2dlZCA9IHRydWUKICAgICAgICAgICAgICAgIExPRygncnJfcmlnOiBQYXJ0IDQgKGxhc3QgZXhwYW5z
>>"%B64%" echo aW9uKSByZWFjaGVkIGF0IHRpY2sgJywgdGljaykKICAgICAgICAgICAgZW5kCgogICAgICAgICAgICBpZiB0aWNrIC0gbGFzdFByb2JlTG9nID49IDEwMDAg
>>"%B64%" echo dGhlbgogICAgICAgICAgICAgICAgbGFzdFByb2JlTG9nID0gdGljawogICAgICAgICAgICAgICAgTE9HKCdycl9yaWc6IHRpY2sgJywgdGljaywgJyBzdGFn
>>"%B64%" echo ZT0nLCBzdGFnZSwgJyBNaXNzaW9uTnVtYmVyPScsIG1uKQogICAgICAgICAgICAgICAgaWYgc3RhZ2UgPCAzIHRoZW4KICAgICAgICAgICAgICAgICAgICBQ
>>"%B64%" echo cm9iZUxvZygncHJvYmUnKQogICAgICAgICAgICAgICAgZW5kCiAgICAgICAgICAgIGVuZAogICAgICAgIGVuZCkKICAgICAgICBpZiBub3Qgb2sgdGhlbgog
>>"%B64%" echo ICAgICAgICAgICBMT0coJ3JyX3JpZzogcG9sbCBlcnJvcjogJywgdG9zdHJpbmcoZXJyKSkKICAgICAgICBlbmQKICAgICAgICBXYWl0VGlja3MoMTAwKQog
>>"%B64%" echo ICAgZW5kCmVuZCkK

powershell -NoProfile -Command "[IO.File]::WriteAllBytes('%RIG%', [Convert]::FromBase64String((Get-Content '%B64%' -Raw)))"
del "%B64%" >nul 2>&1
echo.
if not exist "%RIG%" (
    echo ERROR: could not create rr_rig.lua in this folder.
    echo Is the folder writable? Try running as administrator.
    pause
    exit /b 1
)
findstr /c:"rr_rig: v5 started" "%RIG%" >nul
if errorlevel 1 (
    echo ERROR: generated rr_rig.lua is broken - v5 marker not found.
    echo Send a screenshot of this window.
    pause
    exit /b 1
)
for %%F in ("%RIG%") do echo Rig OK: %%~zF bytes, v5 marker found.
findstr /c:"rr_rig: v5 started" "%RIG%"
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
echo Send back rr_run.log. Best markers: forcing MissionNumber,
echo called Part4start ok= true, Part 4 reached, stage lines after it.
pause
