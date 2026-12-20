@echo off
rem TEMPORARY developer build with the TMST add-on (dev\build.py --help).
setlocal
set "ROOT=%~dp0..\..\.."
call "%~dp0..\setup\tmst_python.cmd"
if errorlevel 1 (
    echo TMST build: run Setup Tekken 3 first ^(no Python of its own^).
    exit /b 1
)
"%PY%" "%~dp0build.py" %*
exit /b %errorlevel%
