@echo off
cd /d "%~dp0"
if not defined UPBGE (
    for /f "delims=" %%I in ('where blender.exe 2^>nul') do set "UPBGE=%%I" & goto :found
)
if not defined UPBGE (
    if exist "%USERPROFILE%\3D\upbge-0.50-windows-x64\upbge-0.50-windows-x64\blender.exe" (
        set "UPBGE=%USERPROFILE%\3D\upbge-0.50-windows-x64\upbge-0.50-windows-x64\blender.exe"
    )
)

:found
if not defined UPBGE (
  echo UPBGE blender.exe not found.
  echo Set environment variable UPBGE or add the UPBGE folder to PATH.
  pause
  exit /b
)
if not exist "%UPBGE%" (
  echo blender.exe not found at: %UPBGE%
  echo Set environment variable UPBGE to the correct UPBGE path.
  pause
  exit /b
)
echo Close Main_Game.blend in UPBGE first, then press any key...
pause
"%UPBGE%" -b "Main_Game.blend" --python "scripts\fix_main_game.py"
echo.
echo Done. Look for "lives fix inside: True" above.
pause
