-- 시그널 원장 공개 상태 파일. 손으로 고치지 마세요(app/state.py가 생성).
BEGIN TRANSACTION;
INSERT INTO "alerts" VALUES(1,'000660','dart','주의','조회공시요구(풍문또는보도)에대한답변(미확정)','https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20261217800724','조회공시요구',NULL,'official','2026-12-17','2026-12-17 08:31:02.904237','job:dart_watch','dart:20261217800724:000660');
COMMIT;
