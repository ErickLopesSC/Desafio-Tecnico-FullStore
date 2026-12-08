@echo off
rem Sobe o sistema da escala em http://localhost:8000 (Windows).
rem Na primeira vez: cria o .venv, instala as dependencias Python e compila o frontend.
setlocal
cd /d "%~dp0"

if exist .venv\Scripts\python.exe goto :dependencias
echo [1/3] Criando o ambiente Python em .venv ...
python -m venv .venv >nul 2>nul
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
if not exist .venv\Scripts\python.exe goto :sem_python

:dependencias
echo [1/3] Instalando as dependencias Python (backend\requirements.txt) ...
.venv\Scripts\python -m pip install -q --disable-pip-version-check -r backend\requirements.txt
if errorlevel 1 goto :erro

where npm >nul 2>nul
if errorlevel 1 goto :sem_node
echo [2/3] Compilando o frontend (frontend\dist) ...
pushd frontend
call npm install --no-audit --no-fund --loglevel=error
if errorlevel 1 (popd & goto :erro)
call npm run build
if errorlevel 1 (popd & goto :erro)
popd
goto :servidor

:sem_node
if exist frontend\dist\index.html goto :servidor
>&2 echo iniciar.cmd: Node.js (npm) nao encontrado e o frontend ainda nao foi compilado. Instale o Node.js 18+ e rode de novo.
exit /b 1

:servidor
echo [3/3] Sistema no ar: abra http://localhost:8000 no navegador. Para parar: Ctrl+C.
cd backend
..\.venv\Scripts\python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
exit /b %errorlevel%

:sem_python
>&2 echo iniciar.cmd: Python 3.9 ou mais novo nao encontrado. Instale o Python e rode de novo.
exit /b 9

:erro
>&2 echo iniciar.cmd: algo falhou acima. Leia a mensagem de erro e rode de novo.
exit /b 1
