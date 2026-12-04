-- 시그널 원장 공개 상태 파일. 손으로 고치지 마세요(app/state.py가 생성).
BEGIN TRANSACTION;
INSERT INTO "job_runs" VALUES(27,'intraday_audit','2026-12-01T10:00','succeeded',1,'2026-12-01 01:34:43.530429','2026-12-01 01:34:43.537009','{"experiments": {}, "elapsed_sec": 0.0, "timeout_exceeded": false}',NULL);
INSERT INTO "job_runs" VALUES(28,'paper_engine','2026-12-01T10:30','succeeded',1,'2026-12-01 01:34:43.542797','2026-12-01 01:34:43.555489','{"elapsed_sec": 0.0, "timeout_exceeded": false}',NULL);
INSERT INTO "job_runs" VALUES(29,'pre_brief','2026-12-04','succeeded',1,'2026-12-04 00:48:46.779915','2026-12-04 00:48:56.402960','{"catch_up": {"result": "synced", "date": "2026-12-03", "results": {"stock_daily:KOSPI": {"status": "ok", "created": 935, "duplicate": 0, "corrected": 0}, "index_daily:KOSPI": {"status": "ok", "created": 1, "duplicate": 0, "corrected": 0}, "stock_daily:KOSDAQ": {"status": "ok", "created": 1837, "duplicate": 0, "corrected": 0}, "index_daily:KOSDAQ": {"status": "ok", "created": 1, "duplicate": 0, "corrected": 0}}}, "result": "published", "briefing_id": 9, "facts": 7, "elapsed_sec": 9.6, "timeout_exceeded": false}',NULL);
INSERT INTO "job_runs" VALUES(30,'paper_engine','2026-12-04T09:40','succeeded',1,'2026-12-04 00:48:56.407407','2026-12-04 00:48:56.426935','{"elapsed_sec": 0.0, "timeout_exceeded": false}',NULL);
COMMIT;
