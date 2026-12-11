-- 시그널 원장 공개 상태 파일. 손으로 고치지 마세요(app/state.py가 생성).
BEGIN TRANSACTION;
INSERT INTO "audit_logs" VALUES(9,'2026-12-03 22:00:53.568146','job:dart_corp_codes','dart.corp_codes',NULL,'{"updated": 2664}');
INSERT INTO "audit_logs" VALUES(10,'2026-12-04 00:48:56.401488','job:pre_brief','briefing.published','pre:2026-12-04:v1','null');
INSERT INTO "audit_logs" VALUES(11,'2026-12-04 11:28:08.610382','job:close_brief','briefing.withheld','close:2026-12-04:v2','null');
INSERT INTO "audit_logs" VALUES(12,'2026-12-07 04:06:03.527932','job:pre_brief','briefing.published','pre:2026-12-07:v1','null');
INSERT INTO "audit_logs" VALUES(13,'2026-12-07 07:41:26.662117','job:close_brief','briefing.withheld','close:2026-12-07:v2','null');
INSERT INTO "audit_logs" VALUES(14,'2026-12-08 08:04:07.631791','job:pre_brief','briefing.published','pre:2026-12-08:v1','null');
INSERT INTO "audit_logs" VALUES(15,'2026-12-08 08:04:08.583404','job:close_brief','briefing.withheld','close:2026-12-08:v2','null');
INSERT INTO "audit_logs" VALUES(16,'2026-12-09 07:32:56.410741','job:pre_brief','briefing.published','pre:2026-12-09:v1','null');
INSERT INTO "audit_logs" VALUES(17,'2026-12-09 07:32:57.908334','job:close_brief','briefing.withheld','close:2026-12-09:v2','null');
INSERT INTO "audit_logs" VALUES(18,'2026-12-10 11:09:36.497254','job:pre_brief','briefing.published','pre:2026-12-10:v1','null');
INSERT INTO "audit_logs" VALUES(19,'2026-12-10 11:09:38.122702','job:close_brief','briefing.withheld','close:2026-12-10:v2','null');
INSERT INTO "audit_logs" VALUES(20,'2026-12-11 12:01:02.612580','job:dart_corp_codes','dart.corp_codes',NULL,'{"updated": 1}');
INSERT INTO "audit_logs" VALUES(21,'2026-12-11 12:01:34.061211','job:pre_brief','briefing.published','pre:2026-12-11:v1','null');
INSERT INTO "audit_logs" VALUES(22,'2026-12-11 12:01:35.157996','job:close_brief','briefing.withheld','close:2026-12-11:v2','null');
COMMIT;
