@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "node_path="
set "node_home=%SPECDECK_NODE_HOME%"
if not defined node_home set "node_home=%LOCALAPPDATA%\SpecDeck2\node"
if exist "%node_home%\selected-node" (
  set /p node_candidate=<"%node_home%\selected-node"
  call :select_node
)
if defined node_path goto launch
set "node_candidate=%CODEX_MCP_NODE_PATH%"
call :select_node
if defined node_path goto launch
set "node_candidate=%CODEX_BROWSER_USE_NODE_PATH%"
call :select_node
if defined node_path goto launch
if defined CODEX_ELECTRON_RESOURCES_PATH (
  set "node_candidate=%CODEX_ELECTRON_RESOURCES_PATH%\cua_node\bin\node.exe"
  call :select_node
)
if defined node_path goto launch
set "node_candidate=%CODEX_CLI_PATH%"
call :is_absolute
if not errorlevel 1 (
  for %%I in ("%CODEX_CLI_PATH%") do set "node_candidate=%%~dpIcua_node\bin\node.exe"
  call :select_node
)
if defined node_path goto launch
if defined XDG_CACHE_HOME (
  set "node_candidate=%XDG_CACHE_HOME%\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe"
  call :select_node
)
if defined node_path goto launch
if defined USERPROFILE (
  set "node_candidate=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe"
  call :select_node
)
if defined node_path goto launch
set "node_candidate=%LOCALAPPDATA%"
call :is_absolute
if not errorlevel 1 (
  for /d %%D in ("%LOCALAPPDATA%\OpenAI\Codex\runtimes\cua_node\*") do (
    set "node_candidate=%%~fD\bin\node.exe"
    call :select_node
    if defined node_path goto launch
  )
)
set "node_search_path=%PATH:"=%"
for %%D in ("%node_search_path:;=" "%") do (
  set "node_candidate=%%~D\node.exe"
  call :select_node
  if defined node_path goto launch
)
for /f "delims=" %%N in ('""%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup-node.ps1""') do set "node_path=%%N"
if defined node_path goto launch
exit /b 127

:launch
rem Preserve the exit status even if the installed cache is replaced while Node runs.
"%node_path%" %* & exit

:select_node
call :is_absolute
if errorlevel 1 exit /b 1
if not exist "%node_candidate%" exit /b 1
if exist "%node_candidate%\" exit /b 1
for /f "delims=" %%N in ('""%node_candidate%" "%~dp0node-selection.mjs" "%node_home%""') do set "node_path=%%N"
if not defined node_path exit /b 1
exit /b 0

:is_absolute
if not defined node_candidate exit /b 1
if "%node_candidate:~1,2%"==":\" exit /b 0
if "%node_candidate:~1,2%"==":/" exit /b 0
if "%node_candidate:~0,2%"=="\\" exit /b 0
if "%node_candidate:~0,2%"=="//" exit /b 0
exit /b 1
