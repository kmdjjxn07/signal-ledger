@echo off
chcp 65001 > nul
call .venv\Scripts\activate.bat
rem 코드가 바뀌어 새 표가 생겼으면 내 DB에도 만들어 둔다(기존 기록은 그대로).
python -m app.cli init-db
if errorlevel 1 (echo DB 준비에 실패했습니다. 위 오류 문구를 Claude에게 보여 주세요. & pause & exit /b 1)
echo 브라우저에서 http://localhost:8000 을 여세요. 끄려면 Ctrl+C.
uvicorn app.main:app --host 127.0.0.1 --port 8000
