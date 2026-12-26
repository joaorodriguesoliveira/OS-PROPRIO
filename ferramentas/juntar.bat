@echo off
cd /d "%~dp0"
set ISO=os-proprio-1.0-amd64.iso
set SOMA=310dbbe54d7c50298207bfe2140fa8a2fef419637d28a5bbf83eb17c7ec09533
for %%i in (1 2 3 4 5 6) do if not exist os-proprio-1.0.iso.parte%%i (
  echo Falta o arquivo os-proprio-1.0.iso.parte%%i nesta pasta.
  pause
  exit /b 1
)
echo Juntando as partes...
copy /b os-proprio-1.0.iso.parte1+os-proprio-1.0.iso.parte2+os-proprio-1.0.iso.parte3+os-proprio-1.0.iso.parte4+os-proprio-1.0.iso.parte5+os-proprio-1.0.iso.parte6 %ISO% >nul
echo Conferindo...
certutil -hashfile %ISO% SHA256 | findstr /i %SOMA% >nul
if errorlevel 1 (
  echo ERRO: a ISO ficou diferente do original. Baixe as partes de novo.
) else (
  echo Pronto: %ISO% esta certa e pode ir para o pendrive.
)
pause
