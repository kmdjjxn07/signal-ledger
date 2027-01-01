-- 시그널 원장 공개 상태 파일. 손으로 고치지 마세요(app/state.py가 생성).
BEGIN TRANSACTION;
INSERT INTO "audit_logs" VALUES(300,'2027-01-01 07:54:33.204081','ai:claude','source.add','399','{"grade": "A", "ref": "c20270101-028050-dart3q"}');
INSERT INTO "audit_logs" VALUES(301,'2027-01-01 07:54:33.205179','ai:claude','source.add','400','{"grade": "A", "ref": "c20270101-028050-dart25"}');
INSERT INTO "audit_logs" VALUES(302,'2027-01-01 07:54:33.206006','ai:claude','source.add','401','{"grade": "A", "ref": "c20270101-028050-ir25"}');
INSERT INTO "audit_logs" VALUES(303,'2027-01-01 07:54:33.206767','ai:claude','source.add','402','{"grade": "A", "ref": "c20270101-028050-fadhili"}');
INSERT INTO "audit_logs" VALUES(304,'2027-01-01 07:54:33.207534','ai:claude','source.add','403','{"grade": "C", "ref": "c20270101-028050-mtn1022"}');
INSERT INTO "audit_logs" VALUES(305,'2027-01-01 07:54:33.208514','ai:claude','source.add','404','{"grade": "C", "ref": "c20270101-028050-sat1022"}');
INSERT INTO "audit_logs" VALUES(306,'2027-01-01 07:54:33.209307','ai:claude','source.add','405','{"grade": "C", "ref": "c20270101-028050-cs1216"}');
INSERT INTO "audit_logs" VALUES(307,'2027-01-01 07:54:33.210066','ai:claude','source.add','406','{"grade": "C", "ref": "c20270101-028050-cs0918"}');
INSERT INTO "audit_logs" VALUES(308,'2027-01-01 07:54:33.210779','ai:claude','source.add','407','{"grade": "C", "ref": "c20270101-028050-cs250110"}');
INSERT INTO "audit_logs" VALUES(309,'2027-01-01 07:54:33.211464','ai:claude','source.add','408','{"grade": "C", "ref": "c20270101-028050-cs1026"}');
INSERT INTO "audit_logs" VALUES(310,'2027-01-01 07:54:33.212172','ai:claude','source.add','409','{"grade": "C", "ref": "c20270101-028050-nt0121"}');
INSERT INTO "audit_logs" VALUES(311,'2027-01-01 07:54:33.212869','ai:claude','source.add','410','{"grade": "C", "ref": "c20270101-028050-ib1210"}');
INSERT INTO "audit_logs" VALUES(312,'2027-01-01 07:54:33.213569','ai:claude','source.add','411','{"grade": "C", "ref": "c20270101-028050-guru0809"}');
INSERT INTO "audit_logs" VALUES(313,'2027-01-01 07:54:33.214293','ai:claude','source.add','412','{"grade": "C", "ref": "c20270101-028050-asiae0709"}');
INSERT INTO "audit_logs" VALUES(314,'2027-01-01 07:55:16.730548','ai:claude','source.add','413','{"grade": "C", "ref": "c20270101-028050-fn0508"}');
INSERT INTO "audit_logs" VALUES(315,'2027-01-01 07:55:22.636938','ai:claude','research.submit','028050','{"status": "\ud1b5\uacfc", "version_id": 18}');
COMMIT;
