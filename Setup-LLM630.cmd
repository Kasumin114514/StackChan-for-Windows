@echo off
rem LLM630 preparation only. See docs\module_llm.md for hardware status and package sources.
"%~dp0tools\python\python.exe" -I -B -X utf8 "%~dp0tools\setup_llm630.py" %*
set "result=%errorlevel%"
echo(
pause
exit /b %result%
