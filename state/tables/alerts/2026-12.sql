-- 시그널 원장 공개 상태 파일. 손으로 고치지 마세요(app/state.py가 생성).
BEGIN TRANSACTION;
INSERT INTO "alerts" VALUES(1,'000660','dart','주의','조회공시요구(풍문또는보도)에대한답변(미확정)','https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20261217800724','조회공시요구',NULL,'official','2026-12-17','2026-12-17 08:31:02.904237','job:dart_watch','dart:20261217800724:000660');
INSERT INTO "alerts" VALUES(2,'012330','dart','주의','주요사항보고서(자기주식처분결정)','https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20261218000058','자기주식처분결정',NULL,'official','2026-12-18','2026-12-21 00:01:23.481644','job:dart_watch','dart:20261218000058:012330');
INSERT INTO "alerts" VALUES(3,'005930','ai_news','주의','미국 하원, 첨단 반도체 대중국 수출 규제 강화 법안 가결(대통령 서명만 남음)','http://inews24.com/view/9990682','정책·관세','해당 법안은 인공지능(AI) 반도체의 중국 내 우회 유입을 차단하고 네덜란드 등 주요 장비 공급국의 대중국 수출 규제를 미국 수준으로 강화하는 내용을 골자로 한다.','verified','2026-12-22','2026-12-22 05:21:17.303522','ai:claude','news:005930:9149c04ff2ed1e27b339');
INSERT INTO "alerts" VALUES(4,'005930','ai_news','주의','IBK투자증권, 환율·DS·MX 추정치 조정으로 삼성전자 4분기 실적 전망치 하향','https://kr.investing.com/news/stock-market-news/article-2217713','실적 전망','삼성전자가 환율 영향과 DS·MX 사업부 추정치 조정으로 올해 4분기 실적 전망치가 하향됐으나, 메모리 수요에 대한 우려가 공급 과잉을 의미하지 않는다는 평가다.','restricted','2026-12-23','2026-12-23 02:21:21.346193','ai:claude','news:005930:946cbf138a649123a1fa');
INSERT INTO "alerts" VALUES(5,'009830','dart','주의','풍문또는보도에대한해명(미확정)','https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20261229800603','풍문또는보도에대한해명',NULL,'official','2026-12-29','2026-12-29 23:32:02.278374','job:dart_watch','dart:20261229800603:009830');
COMMIT;
