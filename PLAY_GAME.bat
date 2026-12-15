@echo off
cd /d "%~dp0"
if not defined UPBGE_PLAYER (
    for /f "delims=" %%I in ('where blenderplayer.exe 2^>nul') do set "UPBGE_PLAYER=%%I" & goto :found
)
if not defined UPBGE_PLAYER (
    if exist "%USERPROFILE%\3D\upbge-0.50-windows-x64\upbge-0.50-windows-x64\blenderplayer.exe" (
        set "UPBGE_PLAYER=%USERPROFILE%\3D\upbge-0.50-windows-x64\upbge-0.50-windows-x64\blenderplayer.exe"
    )
)

:found
if defined UPBGE_PLAYER if exist "%UPBGE_PLAYER%" (
    "%UPBGE_PLAYER%" -w 1280 720 Main_Game.blend
) else (
    echo UPBGE blenderplayer.exe tidak ditemukan.
    echo Set environment variable UPBGE_PLAYER atau masukkan folder UPBGE ke PATH.
    pause
)
