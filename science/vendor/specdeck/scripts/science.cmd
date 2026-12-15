@echo off
rem Tail-call the launcher without CALL's second expansion of user arguments.
"%~dp0launch-node.cmd" "%~dp0science.mjs" %*
