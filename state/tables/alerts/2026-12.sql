-- 시그널 원장 공개 상태 파일. 손으로 고치지 마세요(app/state.py가 생성).
BEGIN TRANSACTION;
INSERT INTO "alerts" VALUES(1,'000660','dart','주의','조회공시요구(풍문또는보도)에대한답변(미확정)','https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20261217800724','조회공시요구',NULL,'official','2026-12-17','2026-12-17 08:31:02.904237','job:dart_watch','dart:20261217800724:000660');
INSERT INTO "alerts" VALUES(2,'012330','dart','주의','주요사항보고서(자기주식처분결정)','https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20261218000058','자기주식처분결정',NULL,'official','2026-12-18','2026-12-21 00:01:23.481644','job:dart_watch','dart:20261218000058:012330');
INSERT INTO "alerts" VALUES(3,'005930','ai_news','주의','미국 하원, 첨단 반도체 대중국 수출 규제 강화 법안 가결(대통령 서명만 남음)','http://inews24.com/view/9990682','정책·관세','해당 법안은 인공지능(AI) 반도체의 중국 내 우회 유입을 차단하고 네덜란드 등 주요 장비 공급국의 대중국 수출 규제를 미국 수준으로 강화하는 내용을 골자로 한다.','verified','2026-12-22','2026-12-22 05:21:17.303522','ai:claude','news:005930:9149c04ff2ed1e27b339');
COMMIT;
