-- 시그널 원장 공개 상태 파일. 손으로 고치지 마세요(app/state.py가 생성).
BEGIN TRANSACTION;
INSERT INTO "audit_logs" VALUES(9,'2026-12-03 22:00:53.568146','job:dart_corp_codes','dart.corp_codes',NULL,'{"updated": 2664}');
COMMIT;
