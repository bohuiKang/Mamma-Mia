# PowerShell script to start both servers
Write-Host "MIA SEARCH 시스템 시작 중..." -ForegroundColor Cyan

# Start Backend
Start-Process powershell -ArgumentList "cd backend/FastAPI; uvicorn main:app --reload --port 8000" -WindowStyle Normal

# Start Frontend
Start-Process powershell -ArgumentList "cd frontend; npm run dev" -WindowStyle Normal

Write-Host "백엔드(8000)와 프론트엔드 서버가 각각 새 창에서 실행되었습니다." -ForegroundColor Green
