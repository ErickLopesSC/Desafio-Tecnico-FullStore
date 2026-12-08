@echo off
rem Pontos de atencao de uma escala, em JSON (CONTRATO.md, secao 2).
rem Uso, a partir da raiz do repositorio:  verificar.cmd saida\escala.json
rem Precisa so de Python 3.9 ou mais novo, sem instalar nada: o nucleo usa so a biblioteca padrao.
rem Le os dados da loja do campo `loja` da escala, em dados\ (ou na pasta da variavel DADOS_DIR).
setlocal
set "PYTHONPATH=%~dp0backend"

python -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>nul && goto :python
py -3 -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>nul && goto :py
>&2 echo verificar.cmd: Python 3.9 ou mais novo nao encontrado. Instale o Python e rode de novo.
exit /b 9

:python
python -m escala.verificar %*
exit /b %errorlevel%

:py
py -3 -m escala.verificar %*
exit /b %errorlevel%
