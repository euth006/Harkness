@echo off
setlocal
cd /d "%~dp0interface" || exit /b 1
set "python=..\.venv\Scripts\python.exe"
if not exist "%python%" (
    echo Ambiente Python do OpenPeriferic nao encontrado.
    pause
    exit /b 1
)
:consultar
echo.
echo Bateria dos teclados conectados - OpenPeriferic
echo null indica que nao houve leitura. Nao equivale a 0%%.
echo Diagnostico local v2 - inclui relatorios curtos de 6 e 8 bytes, sem gravar no aparelho.
"%python%" -m periferic.cli teclados --diagnostico
echo.
echo Para comparar, mude a conexao do teclado e aguarde alguns segundos.
choice /c SN /m "Consultar novamente"
if errorlevel 2 exit /b 0
goto consultar
