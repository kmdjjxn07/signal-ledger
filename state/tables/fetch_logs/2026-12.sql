-- 시그널 원장 공개 상태 파일. 손으로 고치지 마세요(app/state.py가 생성).
BEGIN TRANSACTION;
INSERT INTO "fetch_logs" VALUES(37,'dart','corp_codes','2026-12-03 22:00:53.537185','ok',NULL,'',NULL,4024);
INSERT INTO "fetch_logs" VALUES(38,'krx','stock_daily:KOSPI','2026-12-04 00:48:50.037370','ok',NULL,'','d29f6b7c411067d0fa26a463b635145fc70a988ef9a7b23f3174c7d586014c9e',935);
INSERT INTO "fetch_logs" VALUES(39,'krx','index_daily:KOSPI','2026-12-04 00:48:50.326793','ok',NULL,'','98aa09bbe6ea4f2981c9b73cd7ed708b26796e0f752285e96d1fd9224605e682',1);
INSERT INTO "fetch_logs" VALUES(40,'krx','stock_daily:KOSDAQ','2026-12-04 00:48:54.543003','ok',NULL,'','cdcac8ac57ab996fcc7dadfddda20aa640c7287d51537fcbbd5b9da1a393f254',1837);
INSERT INTO "fetch_logs" VALUES(41,'krx','index_daily:KOSDAQ','2026-12-04 00:48:54.811172','ok',NULL,'','2e039793790b07cdacf9cc9bd76a9ce7c5edd29f781d2bce51fd373e49f67a5e',1);
INSERT INTO "fetch_logs" VALUES(42,'fred','latest:DGS10','2026-12-04 00:48:55.051473','ok',NULL,'',NULL,0);
INSERT INTO "fetch_logs" VALUES(43,'fred','latest:DGS2','2026-12-04 00:48:55.578466','ok',NULL,'',NULL,0);
INSERT INTO "fetch_logs" VALUES(44,'fred','latest:SP500','2026-12-04 00:48:55.806587','ok',NULL,'',NULL,0);
INSERT INTO "fetch_logs" VALUES(45,'fred','latest:NASDAQCOM','2026-12-04 00:48:56.018258','ok',NULL,'',NULL,0);
INSERT INTO "fetch_logs" VALUES(46,'fred','latest:DCOILWTICO','2026-12-04 00:48:56.396475','ok',NULL,'',NULL,0);
INSERT INTO "fetch_logs" VALUES(47,'krx','stock_daily:KOSPI','2026-12-04 11:28:07.693792','not_published',NULL,'거래일이지만 아직 발행되지 않음',NULL,0);
INSERT INTO "fetch_logs" VALUES(48,'krx','index_daily:KOSPI','2026-12-04 11:28:07.979967','not_published',NULL,'거래일이지만 아직 발행되지 않음',NULL,0);
INSERT INTO "fetch_logs" VALUES(49,'krx','stock_daily:KOSDAQ','2026-12-04 11:28:08.297207','not_published',NULL,'거래일이지만 아직 발행되지 않음',NULL,0);
INSERT INTO "fetch_logs" VALUES(50,'krx','index_daily:KOSDAQ','2026-12-04 11:28:08.601667','not_published',NULL,'거래일이지만 아직 발행되지 않음',NULL,0);
COMMIT;
