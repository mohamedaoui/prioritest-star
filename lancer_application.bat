@echo off
title PRIORITEST-STAR - application
rem Lance seulement l'application (sans tests ni calculs). Il faut avoir lance run_prioritest.bat au moins une fois.
set DEST=D:\prioritest-star-pfa-etape3
set PYTHONUTF8=1
if not exist "%DEST%\.venv\Scripts\python.exe" (echo Lancez d'abord run_prioritest.bat & pause & exit /b 1)
cd /d "%DEST%\KIT_MULTI_PROJETS"
echo Application : http://localhost:8599  (s'ouvre dans Chrome ; fermer cette fenetre pour l'arreter)
start "" cmd /c "timeout /t 6 /nobreak >nul & (start chrome http://localhost:8599 || start "" http://localhost:8599)"
"%DEST%\.venv\Scripts\python.exe" -m streamlit run app.py --server.headless true --server.port 8599
pause
