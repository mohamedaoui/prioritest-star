@echo off
chcp 65001 >nul
title PRIORITEST-STAR - execution complete
set DEST=D:\prioritest-star-pfa-etape3
set LOG=D:\prioritest-star-pfa-main\run_log.txt
rem Tout sur D: (le disque C: est plein) : environnement, fichiers temporaires, pas de cache pip
set TEMP=D:\prioritest-tmp
set TMP=D:\prioritest-tmp
set PIP_NO_CACHE_DIR=1
rem Accents et symboles (Delta, delta) dans les sorties redirigees vers le journal
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
if not exist D:\prioritest-tmp mkdir D:\prioritest-tmp
echo PRIORITEST-STAR - %date% %time% > "%LOG%"

echo === 1/6 Recuperation du code (branche etape3) ===
if exist "%DEST%\.git" (
  git -C "%DEST%" fetch origin && git -C "%DEST%" checkout -f etape3 && git -C "%DEST%" reset --hard origin/etape3
) else (
  git clone -b etape3 https://github.com/Aymanelgr/prioritest-star-pfa "%DEST%"
)
cd /d "%DEST%\KIT_MULTI_PROJETS" || (echo Code introuvable & pause & exit /b 1)

echo === 2/6 Environnement Python sur D: (premiere fois : quelques minutes) ===
if not exist "%DEST%\.venv\Scripts\python.exe" python -m venv "%DEST%\.venv"
set PY="%DEST%\.venv\Scripts\python.exe"
%PY% -m pip install -q --upgrade pip
%PY% -m pip install -q torch --index-url https://download.pytorch.org/whl/cpu
%PY% -m pip install -q numpy scipy scikit-learn pandas matplotlib joblib streamlit altair optuna xgboost lightgbm imbalanced-learn javalang
%PY% -c "import torch, sklearn, streamlit, optuna, xgboost, lightgbm, imblearn, javalang; print('Dependances OK, torch', torch.__version__)" >> "%LOG%" 2>&1
type "%LOG%"

echo === 3/6 Tests unitaires ===
echo. >> "%LOG%" & echo === TESTS === >> "%LOG%"
%PY% -W ignore -m unittest discover -s tests >> "%LOG%" 2>&1
echo === 4/6 Modele STAR-R sur Ant (environ 1 min) ===
echo. >> "%LOG%" & echo === STAR-R ANT === >> "%LOG%"
%PY% -W ignore train_final.py --project ant --groups 5 --ens 10 >> "%LOG%" 2>&1
echo === 5/6 Etape 5 : confirmation sur six projets reserves ===
echo. >> "%LOG%" & echo === CONFIRMATION === >> "%LOG%"
%PY% -W ignore confirm.py --report >> "%LOG%" 2>&1
echo FIN DES CALCULS >> "%LOG%"
type "%LOG%"

echo.
where java >nul 2>nul || echo ATTENTION : Java introuvable, la page "Analyser du code" ne fonctionnera pas (installer Java 11+).
echo === 6/6 Tableau de bord : http://localhost:8599 (fermer cette fenetre pour l'arreter) ===
rem Ouvre l'application dans Chrome (Comet bloque la connexion de Streamlit a localhost), port fixe 8599
start "" cmd /c "timeout /t 8 /nobreak >nul & (start chrome http://localhost:8599 || start "" http://localhost:8599)"
%PY% -m streamlit run app.py --server.headless true --server.port 8599
pause
