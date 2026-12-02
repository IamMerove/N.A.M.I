@echo off
rem Lanceur de la collecte de veille (planificateur de tâches Windows, vendredi 10h45)
cd /d "%~dp0.."
if not exist logs mkdir logs
echo [%date% %time%] Collecte de veille >> logs\veille.log
set PYTHONIOENCODING=utf-8
"%USERPROFILE%\.local\bin\uv.exe" run python -m src.veille.collecte_rss >> logs\veille.log 2>&1