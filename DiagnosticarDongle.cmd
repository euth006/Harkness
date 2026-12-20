@echo off
setlocal
cd /d "%~dp0interface" || exit /b 1
echo Mantenha o dongle conectado, o cabo desligado e o teclado em 2,4 GHz.
echo Nao digite durante o teste. Use apenas o interruptor do teclado quando solicitado.
echo As respostas do canal FF01 ficam em DiagnosticoDongle.log por este teste.
pause
"..\.venv\Scripts\python.exe" -m periferic.diagnostico_dongle
pause
