@echo off
echo Starting MIA SEARCH Servers...

:: Start Backend
start cmd /k "cd backend/FastAPI && uvicorn main:app --reload --port 8000"

:: Start Frontend
start cmd /k "cd frontend && npm run dev"

echo Backend and Frontend servers are starting...
pause
