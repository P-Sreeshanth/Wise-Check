@echo off
echo ============================================
echo   MOE FactCheck - Quick Start
echo ============================================
echo.

echo Checking .env file...
if not exist .env (
    echo Creating .env from .env.example...
    copy .env.example .env
    echo.
    echo IMPORTANT: Add your GROQ_API_KEY to .env file!
    echo Get your key from: https://console.groq.com/keys
    echo.
    pause
)

echo.
echo Starting Backend API...
start "MOE FactCheck API" cmd /k "uvicorn app.main:app --reload"

timeout /t 3 /nobreak > nul

echo.
echo Starting Frontend...
cd frontend

if not exist node_modules (
    echo Installing frontend dependencies...
    call npm install
)

start "MOE FactCheck UI" cmd /k "npm run dev"

echo.
echo ============================================
echo   Both services are starting!
echo   
echo   API:      http://localhost:8000
echo   Frontend: http://localhost:5173
echo ============================================
