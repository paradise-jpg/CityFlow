@echo off
cd /d "%~dp0"
if exist data echo stop>data\stop.server
