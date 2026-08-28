@echo off
title AITS - AI Playwright Test Script Generator
echo ======================================================================
echo Starting AITS (AI Test Script Generator)...
echo ======================================================================
cd /d "%~dp0backend"

if not exist ".env" (
    if exist ".env.example" (
        copy ".env.example" ".env" >nul
        echo Created .env from .env.example
    )
)

python app.py
pause
