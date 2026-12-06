@echo off
REM Double-click or run: run.bat setup | test | demo | serve | evaluate | benchmark | all
where py >nul 2>nul && (py -3 "%~dp0run.py" %*) || (python "%~dp0run.py" %*)
