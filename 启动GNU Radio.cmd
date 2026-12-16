@echo off
rem GNU Radio Companion launcher - sets up the conda environment and starts GRC
rem --qt : use the Qt interface (supports the Chinese translation)
set "GR_ENV=C:\Users\14853\Documents\radio\gnuradio-env"
set "PATH=%GR_ENV%;%GR_ENV%\Library\bin;%GR_ENV%\Scripts;%PATH%"
set "PYTHONPATH=C:\Users\14853\Documents\radio;%PYTHONPATH%"
start "" "%GR_ENV%\Scripts\gnuradio-companion.exe" --qt
