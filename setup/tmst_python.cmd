@echo off
rem Called by the add-on's .cmd files with ROOT, the Expanded's folder, set:
rem sets PY (python.exe) and PYW (pythonw.exe) to the Expanded's own Python,
rem the one its releases bring (runtime\python, after 1.6.0) or else the one its
rem setup makes (.setup\venv), in its launcher's order. Error level 1: none.
set "PY=%ROOT%\runtime\python\python.exe"
set "PYW=%ROOT%\runtime\python\pythonw.exe"
if not exist "%PYW%" set "PYW=%PY%"
if exist "%PY%" exit /b 0
set "PY=%ROOT%\.setup\venv\Scripts\python.exe"
set "PYW=%ROOT%\.setup\venv\Scripts\pythonw.exe"
if exist "%PY%" exit /b 0
exit /b 1
