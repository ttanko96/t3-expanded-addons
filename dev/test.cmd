@echo off
rem The add-on's unit tests and repository check with the Expanded's own Python
rem (it has numpy), whatever python is on PATH.
setlocal
set "ROOT=%~dp0..\..\.."
call "%~dp0..\setup\tmst_python.cmd"
if errorlevel 1 (
    echo TMST tests: run Setup Tekken 3 first ^(no Python of its own^).
    exit /b 1
)
cd /d "%~dp0.."
"%PY%" -m unittest discover -s tests %*
if errorlevel 1 exit /b %errorlevel%
"%PY%" tools\check_repo.py
exit /b %errorlevel%
