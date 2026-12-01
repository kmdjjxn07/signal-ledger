-- 시그널 원장 공개 상태 파일. 손으로 고치지 마세요(app/state.py가 생성).
BEGIN TRANSACTION;
INSERT INTO "job_runs" VALUES(27,'intraday_audit','2026-12-01T10:00','succeeded',1,'2026-12-01 01:34:43.530429','2026-12-01 01:34:43.537009','{"experiments": {}, "elapsed_sec": 0.0, "timeout_exceeded": false}',NULL);
INSERT INTO "job_runs" VALUES(28,'paper_engine','2026-12-01T10:30','succeeded',1,'2026-12-01 01:34:43.542797','2026-12-01 01:34:43.555489','{"elapsed_sec": 0.0, "timeout_exceeded": false}',NULL);
COMMIT;
