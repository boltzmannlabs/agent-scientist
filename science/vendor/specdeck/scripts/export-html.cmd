@echo off
rem Tail-call to avoid a second expansion of user arguments.
"%~dp0launch-node.cmd" "%~dp0export-html.mjs" %*
