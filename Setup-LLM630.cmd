@echo off
"%~dp0tools\python\python.exe" -I -B -X utf8 "%~dp0tools\setup_llm630.py" %*
set "result=%errorlevel%"
echo(
pause
exit /b %result%
