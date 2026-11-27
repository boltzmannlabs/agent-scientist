@echo off
setlocal
rem The installer always builds an independent bootstrap interpreter. Prefer it
rem so launch does not depend on a stale PATH or the Windows Store Python alias.
for %%V in (candidate baseline) do (
    if exist "%~dp0..\..\environments\%%V\Scripts\python.exe" (
        "%~dp0..\..\environments\%%V\Scripts\python.exe" "%~dp0..\distribution\scripts\launch.py" %*
        exit /b
    )
)
where py.exe >nul 2>nul
if not errorlevel 1 (
    py -3 "%~dp0..\distribution\scripts\launch.py" %*
    exit /b
)
where python.exe >nul 2>nul
if not errorlevel 1 (
    python "%~dp0..\distribution\scripts\launch.py" %*
    exit /b
)
echo Python 3.11 or newer is required. Install Python and reopen the terminal. 1>&2
exit /b 1
