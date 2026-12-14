-- 시그널 원장 공개 상태 파일. 손으로 고치지 마세요(app/state.py가 생성).

PRAGMA foreign_keys=OFF;
BEGIN TRANSACTION;
CREATE TABLE alembic_version (
	version_num VARCHAR(32) NOT NULL, 
	CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);
CREATE TABLE alerts (
	id INTEGER NOT NULL, 
	code VARCHAR(12) NOT NULL, 
	kind VARCHAR(20) NOT NULL, 
	severity VARCHAR(10) NOT NULL, 
	title VARCHAR(300) NOT NULL, 
	url VARCHAR(1000) NOT NULL, 
	matched VARCHAR(100), 
	quote VARCHAR(400), 
	"check" VARCHAR(20) NOT NULL, 
	published_date DATE, 
	detected_at DATETIME NOT NULL, 
	added_by VARCHAR(50) NOT NULL, 
	dedupe_key VARCHAR(120) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_alert_dedupe UNIQUE (dedupe_key)
);
CREATE TABLE audit_logs (
	id INTEGER NOT NULL, 
	at DATETIME NOT NULL, 
	actor VARCHAR(100) NOT NULL, 
	action VARCHAR(100) NOT NULL, 
	target VARCHAR(200), 
	detail JSON, 
	PRIMARY KEY (id)
);
CREATE TABLE briefings (
	id INTEGER NOT NULL, 
	trading_date DATE NOT NULL, 
	kind VARCHAR(10) NOT NULL, 
	version INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	content JSON NOT NULL, 
	created_by VARCHAR(100) NOT NULL, 
	created_at DATETIME NOT NULL, 
	published_at DATETIME, 
	PRIMARY KEY (id)
);
CREATE TABLE calendar_exceptions (
	id INTEGER NOT NULL, 
	day DATE NOT NULL, 
	kind VARCHAR(20) NOT NULL, 
	open_time VARCHAR(5), 
	close_time VARCHAR(5), 
	source_url TEXT NOT NULL, 
	note TEXT, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
);
CREATE TABLE calendar_years (
	year INTEGER NOT NULL, 
	confirmed BOOLEAN NOT NULL, 
	source_url TEXT, 
	confirmed_at DATETIME, 
	regular_open VARCHAR(5) NOT NULL, 
	regular_close VARCHAR(5) NOT NULL, 
	note TEXT, 
	PRIMARY KEY (year)
);
CREATE TABLE experiments (
	id INTEGER NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	initial_capital BIGINT NOT NULL, 
	duration_trading_days INTEGER NOT NULL, 
	max_positions INTEGER NOT NULL, 
	max_position_bp INTEGER NOT NULL, 
	cost_bps INTEGER NOT NULL, 
	benchmark VARCHAR(20) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	execution_owner VARCHAR(50) NOT NULL, 
	created_at DATETIME NOT NULL, 
	config_locked_at DATETIME, 
	start_date DATE, 
	end_date DATE, 
	is_imported_readonly BOOLEAN NOT NULL, 
	PRIMARY KEY (id)
);
CREATE TABLE fetch_logs (
	id INTEGER NOT NULL, 
	provider VARCHAR(50) NOT NULL, 
	operation VARCHAR(100) NOT NULL, 
	requested_at DATETIME NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	http_status INTEGER, 
	detail TEXT, 
	raw_sha256 VARCHAR(64), 
	record_count INTEGER NOT NULL, 
	PRIMARY KEY (id)
);
CREATE TABLE holding_transactions (
	id INTEGER NOT NULL, 
	holding_id INTEGER NOT NULL, 
	trade_date DATE NOT NULL, 
	side VARCHAR(4) NOT NULL, 
	quantity BIGINT NOT NULL, 
	unit_price BIGINT NOT NULL, 
	note TEXT, 
	voids_id INTEGER, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(holding_id) REFERENCES holdings (id), 
	FOREIGN KEY(voids_id) REFERENCES holding_transactions (id)
);
CREATE TABLE holdings (
	id INTEGER NOT NULL, 
	code VARCHAR(12) NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (code)
);
CREATE TABLE hypotheses (
	id INTEGER NOT NULL, 
	uid VARCHAR(30) NOT NULL, 
	code VARCHAR(12) NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	issued_at DATETIME NOT NULL, 
	catalyst TEXT NOT NULL, 
	not_priced_reason TEXT NOT NULL, 
	counter_scenario TEXT NOT NULL, 
	invalidation TEXT NOT NULL, 
	next_check TEXT NOT NULL, 
	base_price BIGINT NOT NULL, 
	base_price_id INTEGER NOT NULL, 
	base_date DATE NOT NULL, 
	direction VARCHAR(4) NOT NULL, 
	short_date DATE NOT NULL, 
	medium_date DATE NOT NULL, 
	quality_tier VARCHAR(12) NOT NULL, 
	quality_score INTEGER NOT NULL, 
	score_breakdown JSON NOT NULL, 
	confidence VARCHAR(10) NOT NULL, 
	research_version_id INTEGER NOT NULL, 
	research_code VARCHAR(12) NOT NULL, 
	research_checked_at DATETIME NOT NULL, 
	source_ids JSON NOT NULL, 
	evaluation_policy VARCHAR(30) NOT NULL, 
	status VARCHAR(20) NOT NULL, issued_by VARCHAR(100), 
	PRIMARY KEY (id), 
	FOREIGN KEY(base_price_id) REFERENCES official_prices (id), 
	FOREIGN KEY(research_version_id) REFERENCES research_versions (id), 
	UNIQUE (uid)
);
CREATE TABLE hypothesis_evaluations (
	id INTEGER NOT NULL, 
	hypothesis_id INTEGER NOT NULL, 
	horizon VARCHAR(10) NOT NULL, 
	judgement_date DATE NOT NULL, 
	price_id INTEGER, 
	close BIGINT, 
	change_pct VARCHAR(20), 
	outcome VARCHAR(10) NOT NULL, 
	reason TEXT NOT NULL, 
	created_at DATETIME NOT NULL, 
	supersedes_id INTEGER, 
	PRIMARY KEY (id), 
	FOREIGN KEY(hypothesis_id) REFERENCES hypotheses (id), 
	FOREIGN KEY(price_id) REFERENCES official_prices (id), 
	FOREIGN KEY(supersedes_id) REFERENCES hypothesis_evaluations (id)
);
CREATE TABLE import_runs (
	id INTEGER NOT NULL, 
	kind VARCHAR(40) NOT NULL, 
	filename VARCHAR(300) NOT NULL, 
	file_sha256 VARCHAR(64) NOT NULL, 
	dry_run BOOLEAN NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	report JSON NOT NULL, 
	backup_path TEXT, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
);
CREATE TABLE instruments (
	code VARCHAR(12) NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	market VARCHAR(20), 
	is_etf BOOLEAN NOT NULL, 
	corp_code VARCHAR(8), 
	sector VARCHAR(100), 
	managed_issue BOOLEAN NOT NULL, 
	source VARCHAR(100) NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (code)
);
CREATE TABLE "investor_flows" (
	id INTEGER NOT NULL, 
	code VARCHAR(12) NOT NULL, 
	trading_date DATE NOT NULL, 
	checked_at DATETIME NOT NULL, 
	scope VARCHAR(40) NOT NULL, 
	investor_type VARCHAR(30) NOT NULL, 
	net_value_krw BIGINT, 
	unit VARCHAR(20) NOT NULL, 
	provider VARCHAR(50) NOT NULL, 
	grade VARCHAR(1) NOT NULL, 
	is_provisional BOOLEAN NOT NULL, 
	raw_sha256 VARCHAR(64) NOT NULL, 
	net_qty BIGINT, 
	note VARCHAR(200), 
	PRIMARY KEY (id)
);
CREATE TABLE job_locks (
	name VARCHAR(100) NOT NULL, 
	holder VARCHAR(100) NOT NULL, 
	acquired_at DATETIME NOT NULL, 
	expires_at DATETIME NOT NULL, 
	PRIMARY KEY (name)
);
CREATE TABLE job_runs (
	id INTEGER NOT NULL, 
	job_name VARCHAR(50) NOT NULL, 
	slot_key VARCHAR(100) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	attempts INTEGER NOT NULL, 
	started_at DATETIME, 
	finished_at DATETIME, 
	summary JSON, 
	error TEXT, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_job_slot UNIQUE (job_name, slot_key)
);
CREATE TABLE legacy_records (
	id INTEGER NOT NULL, 
	kind VARCHAR(40) NOT NULL, 
	original_id VARCHAR(200), 
	content_sha256 VARCHAR(64) NOT NULL, 
	payload JSON NOT NULL, 
	import_id INTEGER NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(import_id) REFERENCES import_runs (id), 
	UNIQUE (content_sha256)
);
CREATE TABLE macro_outlooks (
	id INTEGER NOT NULL, 
	quarter_id VARCHAR(10) NOT NULL, 
	period_start DATE NOT NULL, 
	period_end DATE NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (quarter_id)
);
CREATE TABLE macro_revisions (
	id INTEGER NOT NULL, 
	outlook_id INTEGER NOT NULL, 
	revision_no INTEGER NOT NULL, 
	created_at DATETIME NOT NULL, 
	data_as_of DATE NOT NULL, 
	reason TEXT NOT NULL, 
	content JSON NOT NULL, 
	source_ids JSON NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(outlook_id) REFERENCES macro_outlooks (id)
);
CREATE TABLE observations (
	id INTEGER NOT NULL, 
	code VARCHAR(12) NOT NULL, 
	provider VARCHAR(50) NOT NULL, 
	requested_at DATETIME NOT NULL, 
	received_at DATETIME NOT NULL, 
	source_time DATETIME, 
	price BIGINT, 
	market_status VARCHAR(40), 
	session_type VARCHAR(40), 
	exchange_type VARCHAR(40), 
	eligible BOOLEAN NOT NULL, 
	ineligible_reason TEXT, 
	raw_sha256 VARCHAR(64), 
	PRIMARY KEY (id)
);
CREATE TABLE official_prices (
	id INTEGER NOT NULL, 
	code VARCHAR(12) NOT NULL, 
	trading_date DATE NOT NULL, 
	close BIGINT NOT NULL, 
	open BIGINT, 
	high BIGINT, 
	low BIGINT, 
	volume BIGINT, 
	trading_value BIGINT, 
	market_cap BIGINT, 
	scale INTEGER NOT NULL, 
	provider VARCHAR(50) NOT NULL, 
	source_url TEXT, 
	raw_sha256 VARCHAR(64) NOT NULL, 
	fetched_at DATETIME NOT NULL, 
	supersedes_id INTEGER, 
	PRIMARY KEY (id), 
	FOREIGN KEY(supersedes_id) REFERENCES official_prices (id), 
	CONSTRAINT uq_official_price_content UNIQUE (code, trading_date, raw_sha256)
);
CREATE TABLE paper_events (
	id INTEGER NOT NULL, 
	experiment_id INTEGER NOT NULL, 
	seq INTEGER NOT NULL, 
	type VARCHAR(20) NOT NULL, 
	at DATETIME NOT NULL, 
	payload JSON NOT NULL, 
	idempotency_key VARCHAR(200), 
	prev_hash VARCHAR(64) NOT NULL, 
	hash VARCHAR(64) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(experiment_id) REFERENCES experiments (id), 
	CONSTRAINT uq_paper_seq UNIQUE (experiment_id, seq), 
	UNIQUE (idempotency_key)
);
CREATE TABLE raw_documents (
	sha256 VARCHAR(64) NOT NULL, 
	provider VARCHAR(50) NOT NULL, 
	url TEXT, 
	media_type VARCHAR(100) NOT NULL, 
	body TEXT NOT NULL, 
	fetched_at DATETIME NOT NULL, 
	PRIMARY KEY (sha256)
);
CREATE TABLE research_versions (
	id INTEGER NOT NULL, 
	code VARCHAR(12) NOT NULL, 
	checked_at DATETIME NOT NULL, 
	items JSON NOT NULL, 
	red_flags JSON NOT NULL, 
	liquidity_ok BOOLEAN, 
	status VARCHAR(20) NOT NULL, 
	core_passed BOOLEAN NOT NULL, 
	fully_verified_items INTEGER NOT NULL, 
	failed_reasons JSON NOT NULL, 
	next_checks JSON NOT NULL, 
	is_current_candidate BOOLEAN NOT NULL, 
	created_by VARCHAR(100) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
);
CREATE TABLE settings (
	"key" VARCHAR(100) NOT NULL, 
	value JSON NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY ("key")
);
CREATE TABLE "sources" (
	id INTEGER NOT NULL, 
	url TEXT NOT NULL, 
	title TEXT NOT NULL, 
	provider VARCHAR(100) NOT NULL, 
	grade VARCHAR(1) NOT NULL, 
	origin_key VARCHAR(200) NOT NULL, 
	is_company_claim BOOLEAN NOT NULL, 
	published_at DATETIME, 
	checked_at DATETIME NOT NULL, 
	raw_sha256 VARCHAR(64), 
	note TEXT, 
	created_at DATETIME NOT NULL, 
	ref_key VARCHAR(100), added_by VARCHAR(100), 
	PRIMARY KEY (id), 
	CONSTRAINT uq_sources_ref_key UNIQUE (ref_key)
);
CREATE TABLE user_sessions (
	id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	token_hash VARCHAR(64) NOT NULL, 
	csrf_token VARCHAR(64) NOT NULL, 
	created_at DATETIME NOT NULL, 
	expires_at DATETIME NOT NULL, 
	revoked BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	UNIQUE (token_hash)
);
CREATE TABLE users (
	id INTEGER NOT NULL, 
	username VARCHAR(64) NOT NULL, 
	password_hash VARCHAR(300) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (username)
);
CREATE INDEX ix_alerts_code ON alerts (code);
CREATE INDEX ix_briefings_trading_date ON briefings (trading_date);
CREATE INDEX ix_calendar_exceptions_day ON calendar_exceptions (day);
CREATE INDEX ix_holding_transactions_holding_id ON holding_transactions (holding_id);
CREATE INDEX ix_hypotheses_code ON hypotheses (code);
CREATE INDEX ix_hypothesis_evaluations_hypothesis_id ON hypothesis_evaluations (hypothesis_id);
CREATE INDEX ix_investor_flows_code ON investor_flows (code);
CREATE INDEX ix_observations_code ON observations (code);
CREATE INDEX ix_official_prices_code ON official_prices (code);
CREATE INDEX ix_official_prices_trading_date ON official_prices (trading_date);
CREATE INDEX ix_paper_events_experiment_id ON paper_events (experiment_id);
CREATE INDEX ix_research_versions_code ON research_versions (code);
INSERT INTO "alembic_version" VALUES('0005');
INSERT INTO "briefings" VALUES(1,'2026-11-27','pre',1,'published','{"summary": "\ud655\uc778\ub41c \uc0ac\uc2e4\ub9cc \uc815\ub9ac\ud588\uc2b5\ub2c8\ub2e4. \ud574\uc11d\uc740 \uc544\uc9c1 \uc791\uc131\ub418\uc9c0 \uc54a\uc558\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [{"text": "\ucf54\uc2a4\ud53c \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-11-26)", "value": "4,711.21", "source_id": 1, "grade": "A", "checked_at": "2026-11-26T23:50:51.906490", "official_price_id": 936, "detail": "\uac70\ub798\ub7c9 170,956,646 \u00b7 \uac70\ub798\ub300\uae08 12,972,411,604,861\uc6d0"}, {"text": "\ucf54\uc2a4\ub2e5 \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-11-26)", "value": "655.71", "source_id": 2, "grade": "A", "checked_at": "2026-11-26T23:51:00.505510", "official_price_id": 2774, "detail": "\uac70\ub798\ub7c9 413,925,740 \u00b7 \uac70\ub798\ub300\uae08 5,092,250,424,267\uc6d0"}, {"text": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10) \u2014 \uad00\uce21\uc77c 2026-11-24", "value": "4.91", "source_id": 3, "grade": "B", "checked_at": "2026-11-26T23:51:00.761895"}, {"text": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2) \u2014 \uad00\uce21\uc77c 2026-11-24", "value": "4.63", "source_id": 4, "grade": "B", "checked_at": "2026-11-26T23:51:00.982359"}, {"text": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-11-24", "value": "7201.09", "source_id": 5, "grade": "B", "checked_at": "2026-11-26T23:51:01.184634"}, {"text": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-11-25", "value": "23585.8", "source_id": 6, "grade": "B", "checked_at": "2026-11-26T23:51:01.408027"}, {"text": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO) \u2014 \uad00\uce21\uc77c 2026-11-24", "value": "82.24", "source_id": 7, "grade": "B", "checked_at": "2026-11-26T23:51:01.587820"}], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-11-26)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ucf54\uc2a4\ub2e5 (2026-11-26)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-11-24"}, {"item": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-11-24"}, {"item": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-11-24"}, {"item": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-11-25"}, {"item": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-11-24"}, {"item": "\uc6d0\u00b7\ub2ec\ub7ec \ud658\uc728(\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00)", "status": "not_configured", "detail": "\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00 \uacf5\uae09\uc790(\uc608: \ud55c\uad6d\uc740\ud589 ECOS) \ubbf8\uc5f0\uacb0 \u2014 \ub2e4\ub978 \ud658\uc728\ub85c \ub300\uccb4\ud558\uc9c0 \uc54a\uc74c"}, {"item": "AI \ud574\uc11d", "status": "not_configured", "detail": "AI \ubbf8\uc5f0\uacb0 \u2014 \ud574\uc11d\uc740 \uad00\ub9ac\uc790\uac00 \uc9c1\uc811 \uc791\uc131"}], "provenance": "job", "checked_at": "2026-11-26T23:51:01.588730"}','job:pre_brief','2026-11-26 23:51:01.590655','2026-11-26 23:51:01.589878');
INSERT INTO "briefings" VALUES(2,'2026-11-27','close',1,'scheduled','{"summary": "\uc624\ub298 \uc7a5 \ub9c8\uac10 \ud6c4 \ubc1c\ud589 \uc608\uc815", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [], "provenance": null}','job:pre_brief','2026-11-26 23:51:01.593414',NULL);
INSERT INTO "briefings" VALUES(3,'2026-11-27','close',2,'withheld','{"summary": "\ud544\uc218 \ub9c8\uac10 \uc218\uce58\uac00 \uac80\uc99d\ub418\uc9c0 \uc54a\uc544 \uc815\uc2dd \ubc1c\ud589\uc744 \ubcf4\ub958\ud588\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-11-27)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\ucf54\uc2a4\ub2e5 (2026-11-27)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\uc678\uad6d\uc778\u00b7\uae30\uad00\u00b7\uac1c\uc778 \uc218\uae09(\uc2dc\uc7a5 \uc804\uccb4)", "status": "not_configured", "detail": "\uc694\uac74\uc744 \ub9cc\uc871\ud558\ub294 \uc218\uae09 \uacf5\uae09\uc790 \ubbf8\uc5f0\uacb0", "required": false}], "provenance": "job", "checked_at": "2026-11-27T07:28:29.203145"}','job:close_brief','2026-11-27 07:28:29.204646',NULL);
INSERT INTO "briefings" VALUES(4,'2026-11-30','pre',1,'published','{"summary": "\ud655\uc778\ub41c \uc0ac\uc2e4\ub9cc \uc815\ub9ac\ud588\uc2b5\ub2c8\ub2e4. \ud574\uc11d\uc740 \uc544\uc9c1 \uc791\uc131\ub418\uc9c0 \uc54a\uc558\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [{"text": "\ucf54\uc2a4\ud53c \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-11-27)", "value": "4,915.68", "source_id": 8, "grade": "A", "checked_at": "2026-11-29T23:40:55.024498", "official_price_id": 3710, "detail": "\uac70\ub798\ub7c9 187,555,842 \u00b7 \uac70\ub798\ub300\uae08 13,510,721,728,447\uc6d0"}, {"text": "\ucf54\uc2a4\ub2e5 \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-11-27)", "value": "708.99", "source_id": 9, "grade": "A", "checked_at": "2026-11-29T23:40:59.407142", "official_price_id": 5547, "detail": "\uac70\ub798\ub7c9 517,275,643 \u00b7 \uac70\ub798\ub300\uae08 6,745,569,367,176\uc6d0"}, {"text": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10) \u2014 \uad00\uce21\uc77c 2026-11-25", "value": "4.85", "source_id": 10, "grade": "B", "checked_at": "2026-11-29T23:40:59.727556"}, {"text": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2) \u2014 \uad00\uce21\uc77c 2026-11-25", "value": "4.61", "source_id": 11, "grade": "B", "checked_at": "2026-11-29T23:41:00.029751"}, {"text": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-11-25", "value": "7182.78", "source_id": 12, "grade": "B", "checked_at": "2026-11-29T23:41:00.580380"}, {"text": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-11-27", "value": "24129.5", "source_id": 13, "grade": "B", "checked_at": "2026-11-29T23:41:00.883948"}, {"text": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO) \u2014 \uad00\uce21\uc77c 2026-11-24", "value": "82.24", "source_id": 14, "grade": "B", "checked_at": "2026-11-29T23:41:01.145969"}], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-11-27)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ucf54\uc2a4\ub2e5 (2026-11-27)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-11-25"}, {"item": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-11-25"}, {"item": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-11-25"}, {"item": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-11-27"}, {"item": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-11-24"}, {"item": "\uc6d0\u00b7\ub2ec\ub7ec \ud658\uc728(\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00)", "status": "not_configured", "detail": "\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00 \uacf5\uae09\uc790(\uc608: \ud55c\uad6d\uc740\ud589 ECOS) \ubbf8\uc5f0\uacb0 \u2014 \ub2e4\ub978 \ud658\uc728\ub85c \ub300\uccb4\ud558\uc9c0 \uc54a\uc74c"}, {"item": "AI \ud574\uc11d", "status": "not_configured", "detail": "AI \ubbf8\uc5f0\uacb0 \u2014 \ud574\uc11d\uc740 \uad00\ub9ac\uc790\uac00 \uc9c1\uc811 \uc791\uc131"}], "provenance": "job", "checked_at": "2026-11-29T23:41:01.146712"}','job:pre_brief','2026-11-29 23:41:01.148147','2026-11-29 23:41:01.147605');
INSERT INTO "briefings" VALUES(5,'2026-11-30','close',1,'scheduled','{"summary": "\uc624\ub298 \uc7a5 \ub9c8\uac10 \ud6c4 \ubc1c\ud589 \uc608\uc815", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [], "provenance": null}','job:pre_brief','2026-11-29 23:41:01.149933',NULL);
INSERT INTO "briefings" VALUES(6,'2026-11-30','close',2,'withheld','{"summary": "\ud544\uc218 \ub9c8\uac10 \uc218\uce58\uac00 \uac80\uc99d\ub418\uc9c0 \uc54a\uc544 \uc815\uc2dd \ubc1c\ud589\uc744 \ubcf4\ub958\ud588\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-11-30)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\ucf54\uc2a4\ub2e5 (2026-11-30)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\uc678\uad6d\uc778\u00b7\uae30\uad00\u00b7\uac1c\uc778 \uc218\uae09(\uc2dc\uc7a5 \uc804\uccb4)", "status": "not_configured", "detail": "\uc694\uac74\uc744 \ub9cc\uc871\ud558\ub294 \uc218\uae09 \uacf5\uae09\uc790 \ubbf8\uc5f0\uacb0", "required": false}], "provenance": "job", "checked_at": "2026-11-30T08:06:37.404697"}','job:close_brief','2026-11-30 08:06:37.406223',NULL);
INSERT INTO "briefings" VALUES(7,'2026-12-01','pre',1,'published','{"summary": "\ud655\uc778\ub41c \uc0ac\uc2e4\ub9cc \uc815\ub9ac\ud588\uc2b5\ub2c8\ub2e4. \ud574\uc11d\uc740 \uc544\uc9c1 \uc791\uc131\ub418\uc9c0 \uc54a\uc558\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [{"text": "\ucf54\uc2a4\ud53c \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-11-30)", "value": "5,221.17", "source_id": 15, "grade": "A", "checked_at": "2026-11-30T23:56:36.234511", "official_price_id": 6483, "detail": "\uac70\ub798\ub7c9 255,434,581 \u00b7 \uac70\ub798\ub300\uae08 25,800,322,139,229\uc6d0"}, {"text": "\ucf54\uc2a4\ub2e5 \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-11-30)", "value": "736.55", "source_id": 16, "grade": "A", "checked_at": "2026-11-30T23:56:41.241871", "official_price_id": 8321, "detail": "\uac70\ub798\ub7c9 553,978,753 \u00b7 \uac70\ub798\ub300\uae08 7,308,688,849,260\uc6d0"}, {"text": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10) \u2014 \uad00\uce21\uc77c 2026-11-27", "value": "4.94", "source_id": 17, "grade": "B", "checked_at": "2026-11-30T23:56:41.493049"}, {"text": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2) \u2014 \uad00\uce21\uc77c 2026-11-27", "value": "4.69", "source_id": 18, "grade": "B", "checked_at": "2026-11-30T23:56:41.646722"}, {"text": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-11-27", "value": "7297.49", "source_id": 19, "grade": "B", "checked_at": "2026-11-30T23:56:41.846802"}, {"text": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-11-27", "value": "24129.5", "source_id": 20, "grade": "B", "checked_at": "2026-11-30T23:56:42.076387"}, {"text": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO) \u2014 \uad00\uce21\uc77c 2026-11-24", "value": "82.24", "source_id": 21, "grade": "B", "checked_at": "2026-11-30T23:56:42.273384"}], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-11-30)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ucf54\uc2a4\ub2e5 (2026-11-30)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-11-27"}, {"item": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-11-27"}, {"item": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-11-27"}, {"item": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-11-27"}, {"item": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-11-24"}, {"item": "\uc6d0\u00b7\ub2ec\ub7ec \ud658\uc728(\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00)", "status": "not_configured", "detail": "\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00 \uacf5\uae09\uc790(\uc608: \ud55c\uad6d\uc740\ud589 ECOS) \ubbf8\uc5f0\uacb0 \u2014 \ub2e4\ub978 \ud658\uc728\ub85c \ub300\uccb4\ud558\uc9c0 \uc54a\uc74c"}, {"item": "AI \ud574\uc11d", "status": "not_configured", "detail": "AI \ubbf8\uc5f0\uacb0 \u2014 \ud574\uc11d\uc740 \uad00\ub9ac\uc790\uac00 \uc9c1\uc811 \uc791\uc131"}], "provenance": "job", "checked_at": "2026-11-30T23:56:42.274213"}','job:pre_brief','2026-11-30 23:56:42.275833','2026-11-30 23:56:42.275227');
INSERT INTO "briefings" VALUES(8,'2026-12-01','close',1,'scheduled','{"summary": "\uc624\ub298 \uc7a5 \ub9c8\uac10 \ud6c4 \ubc1c\ud589 \uc608\uc815", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [], "provenance": null}','job:pre_brief','2026-11-30 23:56:42.278072',NULL);
INSERT INTO "briefings" VALUES(9,'2026-12-04','pre',1,'published','{"summary": "\ud655\uc778\ub41c \uc0ac\uc2e4\ub9cc \uc815\ub9ac\ud588\uc2b5\ub2c8\ub2e4. \ud574\uc11d\uc740 \uc544\uc9c1 \uc791\uc131\ub418\uc9c0 \uc54a\uc558\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [{"text": "\ucf54\uc2a4\ud53c \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-12-03)", "value": "5,518.27", "source_id": 22, "grade": "A", "checked_at": "2026-12-04T00:48:50.326541", "official_price_id": 9257, "detail": "\uac70\ub798\ub7c9 280,365,321 \u00b7 \uac70\ub798\ub300\uae08 19,261,192,336,672\uc6d0"}, {"text": "\ucf54\uc2a4\ub2e5 \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-12-03)", "value": "756.13", "source_id": 23, "grade": "A", "checked_at": "2026-12-04T00:48:54.810889", "official_price_id": 11095, "detail": "\uac70\ub798\ub7c9 684,387,673 \u00b7 \uac70\ub798\ub300\uae08 7,297,893,920,270\uc6d0"}, {"text": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10) \u2014 \uad00\uce21\uc77c 2026-12-02", "value": "5.07", "source_id": 24, "grade": "B", "checked_at": "2026-12-04T00:48:55.051874"}, {"text": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2) \u2014 \uad00\uce21\uc77c 2026-12-02", "value": "4.86", "source_id": 25, "grade": "B", "checked_at": "2026-12-04T00:48:55.578878"}, {"text": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-12-02", "value": "7401.26", "source_id": 26, "grade": "B", "checked_at": "2026-12-04T00:48:55.806998"}, {"text": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-12-02", "value": "24689.01", "source_id": 27, "grade": "B", "checked_at": "2026-12-04T00:48:56.018671"}, {"text": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO) \u2014 \uad00\uce21\uc77c 2026-12-01", "value": "86.72", "source_id": 28, "grade": "B", "checked_at": "2026-12-04T00:48:56.396879"}], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-12-03)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ucf54\uc2a4\ub2e5 (2026-12-03)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-02"}, {"item": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-02"}, {"item": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-02"}, {"item": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-02"}, {"item": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-01"}, {"item": "\uc6d0\u00b7\ub2ec\ub7ec \ud658\uc728(\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00)", "status": "not_configured", "detail": "\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00 \uacf5\uae09\uc790(\uc608: \ud55c\uad6d\uc740\ud589 ECOS) \ubbf8\uc5f0\uacb0 \u2014 \ub2e4\ub978 \ud658\uc728\ub85c \ub300\uccb4\ud558\uc9c0 \uc54a\uc74c"}, {"item": "AI \ud574\uc11d", "status": "not_configured", "detail": "AI \ubbf8\uc5f0\uacb0 \u2014 \ud574\uc11d\uc740 \uad00\ub9ac\uc790\uac00 \uc9c1\uc811 \uc791\uc131"}], "provenance": "job", "checked_at": "2026-12-04T00:48:56.397741"}','job:pre_brief','2026-12-04 00:48:56.399377','2026-12-04 00:48:56.398752');
INSERT INTO "briefings" VALUES(10,'2026-12-04','close',1,'scheduled','{"summary": "\uc624\ub298 \uc7a5 \ub9c8\uac10 \ud6c4 \ubc1c\ud589 \uc608\uc815", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [], "provenance": null}','job:pre_brief','2026-12-04 00:48:56.401670',NULL);
INSERT INTO "briefings" VALUES(11,'2026-12-04','close',2,'withheld','{"summary": "\ud544\uc218 \ub9c8\uac10 \uc218\uce58\uac00 \uac80\uc99d\ub418\uc9c0 \uc54a\uc544 \uc815\uc2dd \ubc1c\ud589\uc744 \ubcf4\ub958\ud588\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-12-04)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\ucf54\uc2a4\ub2e5 (2026-12-04)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\uc678\uad6d\uc778\u00b7\uae30\uad00\u00b7\uac1c\uc778 \uc218\uae09(\uc2dc\uc7a5 \uc804\uccb4)", "status": "not_configured", "detail": "\uc694\uac74\uc744 \ub9cc\uc871\ud558\ub294 \uc218\uae09 \uacf5\uae09\uc790 \ubbf8\uc5f0\uacb0", "required": false}], "provenance": "job", "checked_at": "2026-12-04T11:28:08.608306"}','job:close_brief','2026-12-04 11:28:08.609699',NULL);
INSERT INTO "briefings" VALUES(12,'2026-12-07','pre',1,'published','{"summary": "\ud655\uc778\ub41c \uc0ac\uc2e4\ub9cc \uc815\ub9ac\ud588\uc2b5\ub2c8\ub2e4. \ud574\uc11d\uc740 \uc544\uc9c1 \uc791\uc131\ub418\uc9c0 \uc54a\uc558\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [{"text": "\ucf54\uc2a4\ud53c \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-12-04)", "value": "5,241.55", "source_id": 29, "grade": "A", "checked_at": "2026-12-07T04:05:58.168691", "official_price_id": 12031, "detail": "\uac70\ub798\ub7c9 261,686,197 \u00b7 \uac70\ub798\ub300\uae08 26,045,588,529,869\uc6d0"}, {"text": "\ucf54\uc2a4\ub2e5 \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-12-04)", "value": "711.39", "source_id": 30, "grade": "A", "checked_at": "2026-12-07T04:06:01.899245", "official_price_id": 13869, "detail": "\uac70\ub798\ub7c9 722,855,503 \u00b7 \uac70\ub798\ub300\uae08 9,280,035,480,798\uc6d0"}, {"text": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10) \u2014 \uad00\uce21\uc77c 2026-12-03", "value": "5.08", "source_id": 31, "grade": "B", "checked_at": "2026-12-07T04:06:02.283180"}, {"text": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2) \u2014 \uad00\uce21\uc77c 2026-12-03", "value": "4.86", "source_id": 32, "grade": "B", "checked_at": "2026-12-07T04:06:02.564985"}, {"text": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-12-03", "value": "7405.98", "source_id": 33, "grade": "B", "checked_at": "2026-12-07T04:06:02.813554"}, {"text": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-12-04", "value": "24186.78", "source_id": 34, "grade": "B", "checked_at": "2026-12-07T04:06:03.113222"}, {"text": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO) \u2014 \uad00\uce21\uc77c 2026-12-01", "value": "86.72", "source_id": 35, "grade": "B", "checked_at": "2026-12-07T04:06:03.524178"}], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-12-04)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ucf54\uc2a4\ub2e5 (2026-12-04)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-03"}, {"item": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-03"}, {"item": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-03"}, {"item": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-04"}, {"item": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-01"}, {"item": "\uc6d0\u00b7\ub2ec\ub7ec \ud658\uc728(\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00)", "status": "not_configured", "detail": "\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00 \uacf5\uae09\uc790(\uc608: \ud55c\uad6d\uc740\ud589 ECOS) \ubbf8\uc5f0\uacb0 \u2014 \ub2e4\ub978 \ud658\uc728\ub85c \ub300\uccb4\ud558\uc9c0 \uc54a\uc74c"}, {"item": "AI \ud574\uc11d", "status": "not_configured", "detail": "AI \ubbf8\uc5f0\uacb0 \u2014 \ud574\uc11d\uc740 \uad00\ub9ac\uc790\uac00 \uc9c1\uc811 \uc791\uc131"}], "provenance": "job", "checked_at": "2026-12-07T04:06:03.524906"}','job:pre_brief','2026-12-07 04:06:03.526337','2026-12-07 04:06:03.525808');
INSERT INTO "briefings" VALUES(13,'2026-12-07','close',1,'scheduled','{"summary": "\uc624\ub298 \uc7a5 \ub9c8\uac10 \ud6c4 \ubc1c\ud589 \uc608\uc815", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [], "provenance": null}','job:pre_brief','2026-12-07 04:06:03.528069',NULL);
INSERT INTO "briefings" VALUES(14,'2026-12-07','close',2,'withheld','{"summary": "\ud544\uc218 \ub9c8\uac10 \uc218\uce58\uac00 \uac80\uc99d\ub418\uc9c0 \uc54a\uc544 \uc815\uc2dd \ubc1c\ud589\uc744 \ubcf4\ub958\ud588\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-12-07)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\ucf54\uc2a4\ub2e5 (2026-12-07)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\uc678\uad6d\uc778\u00b7\uae30\uad00\u00b7\uac1c\uc778 \uc218\uae09(\uc2dc\uc7a5 \uc804\uccb4)", "status": "not_configured", "detail": "\uc694\uac74\uc744 \ub9cc\uc871\ud558\ub294 \uc218\uae09 \uacf5\uae09\uc790 \ubbf8\uc5f0\uacb0", "required": false}], "provenance": "job", "checked_at": "2026-12-07T07:41:26.659299"}','job:close_brief','2026-12-07 07:41:26.661153',NULL);
INSERT INTO "briefings" VALUES(15,'2026-12-08','pre',1,'published','{"summary": "\ud655\uc778\ub41c \uc0ac\uc2e4\ub9cc \uc815\ub9ac\ud588\uc2b5\ub2c8\ub2e4. \ud574\uc11d\uc740 \uc544\uc9c1 \uc791\uc131\ub418\uc9c0 \uc54a\uc558\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [{"text": "\ucf54\uc2a4\ud53c \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-12-07)", "value": "5,223.94", "source_id": 36, "grade": "A", "checked_at": "2026-12-08T08:03:59.919049", "official_price_id": 14805, "detail": "\uac70\ub798\ub7c9 198,615,642 \u00b7 \uac70\ub798\ub300\uae08 15,648,021,851,446\uc6d0"}, {"text": "\ucf54\uc2a4\ub2e5 \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-12-07)", "value": "707.27", "source_id": 37, "grade": "A", "checked_at": "2026-12-08T08:04:06.199560", "official_price_id": 16643, "detail": "\uac70\ub798\ub7c9 657,752,108 \u00b7 \uac70\ub798\ub300\uae08 7,172,931,729,720\uc6d0"}, {"text": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10) \u2014 \uad00\uce21\uc77c 2026-12-04", "value": "5.01", "source_id": 38, "grade": "B", "checked_at": "2026-12-08T08:04:06.530666"}, {"text": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2) \u2014 \uad00\uce21\uc77c 2026-12-04", "value": "4.79", "source_id": 39, "grade": "B", "checked_at": "2026-12-08T08:04:06.745044"}, {"text": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-12-07", "value": "7222.54", "source_id": 40, "grade": "B", "checked_at": "2026-12-08T08:04:06.971514"}, {"text": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-12-07", "value": "23826.04", "source_id": 41, "grade": "B", "checked_at": "2026-12-08T08:04:07.299936"}, {"text": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO) \u2014 \uad00\uce21\uc77c 2026-12-01", "value": "86.72", "source_id": 42, "grade": "B", "checked_at": "2026-12-08T08:04:07.626500"}], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-12-07)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ucf54\uc2a4\ub2e5 (2026-12-07)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-04"}, {"item": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-04"}, {"item": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-07"}, {"item": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-07"}, {"item": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-01"}, {"item": "\uc6d0\u00b7\ub2ec\ub7ec \ud658\uc728(\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00)", "status": "not_configured", "detail": "\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00 \uacf5\uae09\uc790(\uc608: \ud55c\uad6d\uc740\ud589 ECOS) \ubbf8\uc5f0\uacb0 \u2014 \ub2e4\ub978 \ud658\uc728\ub85c \ub300\uccb4\ud558\uc9c0 \uc54a\uc74c"}, {"item": "AI \ud574\uc11d", "status": "not_configured", "detail": "AI \ubbf8\uc5f0\uacb0 \u2014 \ud574\uc11d\uc740 \uad00\ub9ac\uc790\uac00 \uc9c1\uc811 \uc791\uc131"}], "provenance": "job", "checked_at": "2026-12-08T08:04:07.627384"}','job:pre_brief','2026-12-08 08:04:07.629274','2026-12-08 08:04:07.628533');
INSERT INTO "briefings" VALUES(16,'2026-12-08','close',1,'scheduled','{"summary": "\uc624\ub298 \uc7a5 \ub9c8\uac10 \ud6c4 \ubc1c\ud589 \uc608\uc815", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [], "provenance": null}','job:pre_brief','2026-12-08 08:04:07.632012',NULL);
INSERT INTO "briefings" VALUES(17,'2026-12-08','close',2,'withheld','{"summary": "\ud544\uc218 \ub9c8\uac10 \uc218\uce58\uac00 \uac80\uc99d\ub418\uc9c0 \uc54a\uc544 \uc815\uc2dd \ubc1c\ud589\uc744 \ubcf4\ub958\ud588\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-12-08)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\ucf54\uc2a4\ub2e5 (2026-12-08)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\uc678\uad6d\uc778\u00b7\uae30\uad00\u00b7\uac1c\uc778 \uc218\uae09(\uc2dc\uc7a5 \uc804\uccb4)", "status": "not_configured", "detail": "\uc694\uac74\uc744 \ub9cc\uc871\ud558\ub294 \uc218\uae09 \uacf5\uae09\uc790 \ubbf8\uc5f0\uacb0", "required": false}], "provenance": "job", "checked_at": "2026-12-08T08:04:08.582579"}','job:close_brief','2026-12-08 08:04:08.583066',NULL);
INSERT INTO "briefings" VALUES(18,'2026-12-09','pre',1,'published','{"summary": "\ud655\uc778\ub41c \uc0ac\uc2e4\ub9cc \uc815\ub9ac\ud588\uc2b5\ub2c8\ub2e4. \ud574\uc11d\uc740 \uc544\uc9c1 \uc791\uc131\ub418\uc9c0 \uc54a\uc558\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [{"text": "\ucf54\uc2a4\ud53c \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-12-08)", "value": "5,328.41", "source_id": 43, "grade": "A", "checked_at": "2026-12-09T07:32:44.486892", "official_price_id": 17579, "detail": "\uac70\ub798\ub7c9 213,692,676 \u00b7 \uac70\ub798\ub300\uae08 15,013,023,765,328\uc6d0"}, {"text": "\ucf54\uc2a4\ub2e5 \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-12-08)", "value": "729.53", "source_id": 44, "grade": "A", "checked_at": "2026-12-09T07:32:52.944554", "official_price_id": 17580, "detail": "\uac70\ub798\ub7c9 588,580,678 \u00b7 \uac70\ub798\ub300\uae08 6,716,714,378,926\uc6d0"}, {"text": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10) \u2014 \uad00\uce21\uc77c 2026-12-07", "value": "5.01", "source_id": 45, "grade": "B", "checked_at": "2026-12-09T07:32:53.339242"}, {"text": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2) \u2014 \uad00\uce21\uc77c 2026-12-07", "value": "4.79", "source_id": 46, "grade": "B", "checked_at": "2026-12-09T07:32:55.188831"}, {"text": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-12-07", "value": "7222.54", "source_id": 47, "grade": "B", "checked_at": "2026-12-09T07:32:55.708813"}, {"text": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-12-08", "value": "24026.1", "source_id": 48, "grade": "B", "checked_at": "2026-12-09T07:32:56.065495"}, {"text": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO) \u2014 \uad00\uce21\uc77c 2026-12-01", "value": "86.72", "source_id": 49, "grade": "B", "checked_at": "2026-12-09T07:32:56.405418"}], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-12-08)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ucf54\uc2a4\ub2e5 (2026-12-08)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-07"}, {"item": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-07"}, {"item": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-07"}, {"item": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-08"}, {"item": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-01"}, {"item": "\uc6d0\u00b7\ub2ec\ub7ec \ud658\uc728(\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00)", "status": "not_configured", "detail": "\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00 \uacf5\uae09\uc790(\uc608: \ud55c\uad6d\uc740\ud589 ECOS) \ubbf8\uc5f0\uacb0 \u2014 \ub2e4\ub978 \ud658\uc728\ub85c \ub300\uccb4\ud558\uc9c0 \uc54a\uc74c"}, {"item": "AI \ud574\uc11d", "status": "not_configured", "detail": "AI \ubbf8\uc5f0\uacb0 \u2014 \ud574\uc11d\uc740 \uad00\ub9ac\uc790\uac00 \uc9c1\uc811 \uc791\uc131"}], "provenance": "job", "checked_at": "2026-12-09T07:32:56.406347"}','job:pre_brief','2026-12-09 07:32:56.408252','2026-12-09 07:32:56.407522');
INSERT INTO "briefings" VALUES(19,'2026-12-09','close',1,'scheduled','{"summary": "\uc624\ub298 \uc7a5 \ub9c8\uac10 \ud6c4 \ubc1c\ud589 \uc608\uc815", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [], "provenance": null}','job:pre_brief','2026-12-09 07:32:56.410968',NULL);
INSERT INTO "briefings" VALUES(20,'2026-12-09','close',2,'withheld','{"summary": "\ud544\uc218 \ub9c8\uac10 \uc218\uce58\uac00 \uac80\uc99d\ub418\uc9c0 \uc54a\uc544 \uc815\uc2dd \ubc1c\ud589\uc744 \ubcf4\ub958\ud588\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-12-09)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\ucf54\uc2a4\ub2e5 (2026-12-09)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\uc678\uad6d\uc778\u00b7\uae30\uad00\u00b7\uac1c\uc778 \uc218\uae09(\uc2dc\uc7a5 \uc804\uccb4)", "status": "not_configured", "detail": "\uc694\uac74\uc744 \ub9cc\uc871\ud558\ub294 \uc218\uae09 \uacf5\uae09\uc790 \ubbf8\uc5f0\uacb0", "required": false}], "provenance": "job", "checked_at": "2026-12-09T07:32:57.907493"}','job:close_brief','2026-12-09 07:32:57.908016',NULL);
INSERT INTO "briefings" VALUES(21,'2026-12-10','pre',1,'published','{"summary": "\ud655\uc778\ub41c \uc0ac\uc2e4\ub9cc \uc815\ub9ac\ud588\uc2b5\ub2c8\ub2e4. \ud574\uc11d\uc740 \uc544\uc9c1 \uc791\uc131\ub418\uc9c0 \uc54a\uc558\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [{"text": "\ucf54\uc2a4\ud53c \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-12-09)", "value": "5,260.88", "source_id": 50, "grade": "A", "checked_at": "2026-12-10T11:09:27.061770", "official_price_id": 18516, "detail": "\uac70\ub798\ub7c9 202,273,498 \u00b7 \uac70\ub798\ub300\uae08 12,687,909,807,124\uc6d0"}, {"text": "\ucf54\uc2a4\ub2e5 \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-12-09)", "value": "724.63", "source_id": 51, "grade": "A", "checked_at": "2026-12-10T11:09:33.175520", "official_price_id": 20352, "detail": "\uac70\ub798\ub7c9 571,451,291 \u00b7 \uac70\ub798\ub300\uae08 6,566,406,635,083\uc6d0"}, {"text": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10) \u2014 \uad00\uce21\uc77c 2026-12-08", "value": "5.01", "source_id": 52, "grade": "B", "checked_at": "2026-12-10T11:09:33.694993"}, {"text": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2) \u2014 \uad00\uce21\uc77c 2026-12-08", "value": "4.83", "source_id": 53, "grade": "B", "checked_at": "2026-12-10T11:09:34.096292"}, {"text": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-12-08", "value": "7257.08", "source_id": 54, "grade": "B", "checked_at": "2026-12-10T11:09:35.056648"}, {"text": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-12-09", "value": "24063.38", "source_id": 55, "grade": "B", "checked_at": "2026-12-10T11:09:35.840319"}, {"text": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO) \u2014 \uad00\uce21\uc77c 2026-12-08", "value": "84.21", "source_id": 56, "grade": "B", "checked_at": "2026-12-10T11:09:36.491972"}], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-12-09)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ucf54\uc2a4\ub2e5 (2026-12-09)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-08"}, {"item": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-08"}, {"item": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-08"}, {"item": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-09"}, {"item": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-08"}, {"item": "\uc6d0\u00b7\ub2ec\ub7ec \ud658\uc728(\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00)", "status": "not_configured", "detail": "\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00 \uacf5\uae09\uc790(\uc608: \ud55c\uad6d\uc740\ud589 ECOS) \ubbf8\uc5f0\uacb0 \u2014 \ub2e4\ub978 \ud658\uc728\ub85c \ub300\uccb4\ud558\uc9c0 \uc54a\uc74c"}, {"item": "AI \ud574\uc11d", "status": "not_configured", "detail": "AI \ubbf8\uc5f0\uacb0 \u2014 \ud574\uc11d\uc740 \uad00\ub9ac\uc790\uac00 \uc9c1\uc811 \uc791\uc131"}], "provenance": "job", "checked_at": "2026-12-10T11:09:36.492882"}','job:pre_brief','2026-12-10 11:09:36.494777','2026-12-10 11:09:36.494013');
INSERT INTO "briefings" VALUES(22,'2026-12-10','close',1,'scheduled','{"summary": "\uc624\ub298 \uc7a5 \ub9c8\uac10 \ud6c4 \ubc1c\ud589 \uc608\uc815", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [], "provenance": null}','job:pre_brief','2026-12-10 11:09:36.497473',NULL);
INSERT INTO "briefings" VALUES(23,'2026-12-10','close',2,'withheld','{"summary": "\ud544\uc218 \ub9c8\uac10 \uc218\uce58\uac00 \uac80\uc99d\ub418\uc9c0 \uc54a\uc544 \uc815\uc2dd \ubc1c\ud589\uc744 \ubcf4\ub958\ud588\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-12-10)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\ucf54\uc2a4\ub2e5 (2026-12-10)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\uc678\uad6d\uc778\u00b7\uae30\uad00\u00b7\uac1c\uc778 \uc218\uae09(\uc2dc\uc7a5 \uc804\uccb4)", "status": "not_configured", "detail": "\uc694\uac74\uc744 \ub9cc\uc871\ud558\ub294 \uc218\uae09 \uacf5\uae09\uc790 \ubbf8\uc5f0\uacb0", "required": false}], "provenance": "job", "checked_at": "2026-12-10T11:09:38.121907"}','job:close_brief','2026-12-10 11:09:38.122390',NULL);
INSERT INTO "briefings" VALUES(24,'2026-12-11','pre',1,'published','{"summary": "\ud655\uc778\ub41c \uc0ac\uc2e4\ub9cc \uc815\ub9ac\ud588\uc2b5\ub2c8\ub2e4. \ud574\uc11d\uc740 \uc544\uc9c1 \uc791\uc131\ub418\uc9c0 \uc54a\uc558\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [{"text": "\ucf54\uc2a4\ud53c \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-12-10)", "value": "5,351.09", "source_id": 57, "grade": "A", "checked_at": "2026-12-11T12:01:07.414735", "official_price_id": 21288, "detail": "\uac70\ub798\ub7c9 260,290,656 \u00b7 \uac70\ub798\ub300\uae08 20,651,963,939,759\uc6d0"}, {"text": "\ucf54\uc2a4\ub2e5 \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-12-10)", "value": "733.78", "source_id": 58, "grade": "A", "checked_at": "2026-12-11T12:01:13.809992", "official_price_id": 23124, "detail": "\uac70\ub798\ub7c9 704,696,879 \u00b7 \uac70\ub798\ub300\uae08 10,001,173,496,638\uc6d0"}, {"text": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10) \u2014 \uad00\uce21\uc77c 2026-12-09", "value": "4.92", "source_id": 59, "grade": "B", "checked_at": "2026-12-11T12:01:17.830949"}, {"text": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2) \u2014 \uad00\uce21\uc77c 2026-12-09", "value": "4.78", "source_id": 60, "grade": "B", "checked_at": "2026-12-11T12:01:23.311196"}, {"text": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-12-09", "value": "7258.07", "source_id": 61, "grade": "B", "checked_at": "2026-12-11T12:01:29.008675"}, {"text": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-12-10", "value": "23334.34", "source_id": 62, "grade": "B", "checked_at": "2026-12-11T12:01:33.665895"}, {"text": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO) \u2014 \uad00\uce21\uc77c 2026-12-08", "value": "84.21", "source_id": 63, "grade": "B", "checked_at": "2026-12-11T12:01:34.056429"}], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-12-10)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ucf54\uc2a4\ub2e5 (2026-12-10)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-09"}, {"item": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-09"}, {"item": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-09"}, {"item": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-10"}, {"item": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-08"}, {"item": "\uc6d0\u00b7\ub2ec\ub7ec \ud658\uc728(\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00)", "status": "not_configured", "detail": "\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00 \uacf5\uae09\uc790(\uc608: \ud55c\uad6d\uc740\ud589 ECOS) \ubbf8\uc5f0\uacb0 \u2014 \ub2e4\ub978 \ud658\uc728\ub85c \ub300\uccb4\ud558\uc9c0 \uc54a\uc74c"}, {"item": "AI \ud574\uc11d", "status": "not_configured", "detail": "AI \ubbf8\uc5f0\uacb0 \u2014 \ud574\uc11d\uc740 \uad00\ub9ac\uc790\uac00 \uc9c1\uc811 \uc791\uc131"}], "provenance": "job", "checked_at": "2026-12-11T12:01:34.057340"}','job:pre_brief','2026-12-11 12:01:34.059247','2026-12-11 12:01:34.058479');
INSERT INTO "briefings" VALUES(25,'2026-12-11','close',1,'scheduled','{"summary": "\uc624\ub298 \uc7a5 \ub9c8\uac10 \ud6c4 \ubc1c\ud589 \uc608\uc815", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [], "provenance": null}','job:pre_brief','2026-12-11 12:01:34.061361',NULL);
INSERT INTO "briefings" VALUES(26,'2026-12-11','close',2,'withheld','{"summary": "\ud544\uc218 \ub9c8\uac10 \uc218\uce58\uac00 \uac80\uc99d\ub418\uc9c0 \uc54a\uc544 \uc815\uc2dd \ubc1c\ud589\uc744 \ubcf4\ub958\ud588\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-12-11)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\ucf54\uc2a4\ub2e5 (2026-12-11)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\uc678\uad6d\uc778\u00b7\uae30\uad00\u00b7\uac1c\uc778 \uc218\uae09(\uc2dc\uc7a5 \uc804\uccb4)", "status": "not_configured", "detail": "\uc694\uac74\uc744 \ub9cc\uc871\ud558\ub294 \uc218\uae09 \uacf5\uae09\uc790 \ubbf8\uc5f0\uacb0", "required": false}], "provenance": "job", "checked_at": "2026-12-11T12:01:35.157160"}','job:close_brief','2026-12-11 12:01:35.157674',NULL);
INSERT INTO "briefings" VALUES(27,'2026-12-14','pre',1,'published','{"summary": "\ud655\uc778\ub41c \uc0ac\uc2e4\ub9cc \uc815\ub9ac\ud588\uc2b5\ub2c8\ub2e4. \ud574\uc11d\uc740 \uc544\uc9c1 \uc791\uc131\ub418\uc9c0 \uc54a\uc558\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [{"text": "\ucf54\uc2a4\ud53c \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-12-11)", "value": "5,064.32", "source_id": 74, "grade": "A", "checked_at": "2026-12-13T23:31:04.515345", "official_price_id": 23125, "detail": "\uac70\ub798\ub7c9 213,559,135 \u00b7 \uac70\ub798\ub300\uae08 15,232,778,906,099\uc6d0"}, {"text": "\ucf54\uc2a4\ub2e5 \uc885\uac00(KRX \uc815\uaddc\uc7a5, 2026-12-11)", "value": "707.88", "source_id": 75, "grade": "A", "checked_at": "2026-12-13T23:31:13.173791", "official_price_id": 23126, "detail": "\uac70\ub798\ub7c9 520,484,539 \u00b7 \uac70\ub798\ub300\uae08 7,787,096,366,143\uc6d0"}, {"text": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10) \u2014 \uad00\uce21\uc77c 2026-12-10", "value": "4.93", "source_id": 76, "grade": "B", "checked_at": "2026-12-13T23:31:13.515789"}, {"text": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2) \u2014 \uad00\uce21\uc77c 2026-12-10", "value": "4.78", "source_id": 77, "grade": "B", "checked_at": "2026-12-13T23:31:13.736517"}, {"text": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-12-11", "value": "7066.17", "source_id": 78, "grade": "B", "checked_at": "2026-12-13T23:31:14.097271"}, {"text": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00) \u2014 \uad00\uce21\uc77c 2026-12-11", "value": "23587.96", "source_id": 79, "grade": "B", "checked_at": "2026-12-13T23:31:14.378184"}, {"text": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO) \u2014 \uad00\uce21\uc77c 2026-12-08", "value": "84.21", "source_id": 80, "grade": "B", "checked_at": "2026-12-13T23:31:14.605701"}], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-12-11)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ucf54\uc2a4\ub2e5 (2026-12-11)", "status": "ok", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4(A)"}, {"item": "\ubbf8\uad6d 10\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS10)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-10"}, {"item": "\ubbf8\uad6d 2\ub144 \uad6d\ucc44 \uc218\uc775\ub960(%, \uc77c\ubcc4, FRED DGS2)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-10"}, {"item": "S&P 500 \uc9c0\uc218(FRED SP500, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-11"}, {"item": "\ub098\uc2a4\ub2e5 \uc885\ud569\uc9c0\uc218(FRED NASDAQCOM, \uc885\uac00)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-11"}, {"item": "WTI \uc6d0\uc720 \ud604\ubb3c\uac00\uaca9(\ub2ec\ub7ec/\ubc30\ub7f4, FRED DCOILWTICO)", "status": "ok", "detail": "\uad00\uce21\uc77c 2026-12-08"}, {"item": "\uc6d0\u00b7\ub2ec\ub7ec \ud658\uc728(\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00)", "status": "not_configured", "detail": "\uc11c\uc6b8 \uc678\ud658\uc2dc\uc7a5 \uc885\uac00 \uacf5\uae09\uc790(\uc608: \ud55c\uad6d\uc740\ud589 ECOS) \ubbf8\uc5f0\uacb0 \u2014 \ub2e4\ub978 \ud658\uc728\ub85c \ub300\uccb4\ud558\uc9c0 \uc54a\uc74c"}, {"item": "AI \ud574\uc11d", "status": "not_configured", "detail": "AI \ubbf8\uc5f0\uacb0 \u2014 \ud574\uc11d\uc740 \uad00\ub9ac\uc790\uac00 \uc9c1\uc811 \uc791\uc131"}], "provenance": "job", "checked_at": "2026-12-13T23:31:14.606486"}','job:pre_brief','2026-12-13 23:31:14.608206','2026-12-13 23:31:14.607527');
INSERT INTO "briefings" VALUES(28,'2026-12-14','close',1,'scheduled','{"summary": "\uc624\ub298 \uc7a5 \ub9c8\uac10 \ud6c4 \ubc1c\ud589 \uc608\uc815", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [], "provenance": null}','job:pre_brief','2026-12-13 23:31:14.613560',NULL);
INSERT INTO "briefings" VALUES(29,'2026-12-14','close',2,'withheld','{"summary": "\ud544\uc218 \ub9c8\uac10 \uc218\uce58\uac00 \uac80\uc99d\ub418\uc9c0 \uc54a\uc544 \uc815\uc2dd \ubc1c\ud589\uc744 \ubcf4\ub958\ud588\uc2b5\ub2c8\ub2e4.", "regime": null, "facts": [], "interpretations": [], "counter_scenarios": [], "next_checks": [], "data_status": [{"item": "\ucf54\uc2a4\ud53c (2026-12-14)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\ucf54\uc2a4\ub2e5 (2026-12-14)", "status": "missing", "detail": "KRX \uacf5\uc2dd \uc77c\ubcc4\uac12 \uc5c6\uc74c", "required": true}, {"item": "\uc678\uad6d\uc778\u00b7\uae30\uad00\u00b7\uac1c\uc778 \uc218\uae09(\uc2dc\uc7a5 \uc804\uccb4)", "status": "not_configured", "detail": "\uc694\uac74\uc744 \ub9cc\uc871\ud558\ub294 \uc218\uae09 \uacf5\uae09\uc790 \ubbf8\uc5f0\uacb0", "required": false}], "provenance": "job", "checked_at": "2026-12-14T07:02:10.665567"}','job:close_brief','2026-12-14 07:02:10.667100',NULL);
INSERT INTO "calendar_exceptions" VALUES(1,'2026-12-25','holiday',NULL,NULL,'https://open.krx.co.kr/contents/MKD/01/0110/01100305/MKD01100305.jsp','공식 휴장일','2026-11-26 15:07:26.350300');
INSERT INTO "calendar_exceptions" VALUES(2,'2026-12-31','holiday',NULL,NULL,'https://open.krx.co.kr/contents/MKD/01/0110/01100305/MKD01100305.jsp','공식 휴장일','2026-11-26 15:07:26.350303');
INSERT INTO "calendar_years" VALUES(2026,1,'https://open.krx.co.kr/contents/MKD/01/0110/01100305/MKD01100305.jsp','2026-11-26 15:07:26.347214','09:00','15:30',NULL);
INSERT INTO "research_versions" VALUES(1,'005930','2026-12-12 15:53:08.654597','{"revenue_model": {"label": "\uc218\uc775\uad6c\uc870\uc640 \uc804\ubb38\uc6a9\uc5b4", "conclusion": "\uc0ac\uc2e4: 2026\ub144 3\ubd84\uae30 \uc5f0\uacb0 \ub9e4\ucd9c\uc740 195.3\uc870 \uc6d0, \uc774 \uc911 \ubc18\ub3c4\uccb4(DS) \ubd80\ubb38\uc774 147.1\uc870 \uc6d0\u00b7\uc601\uc5c5\uc774\uc775 106.5\uc870 \uc6d0\uc73c\ub85c \ub300\ubd80\ubd84\uc744 \ucc28\uc9c0\ud588\ub2e4. \uc678\ubd80 \uc9d1\uacc4\ub85c\ub3c4 \uc0bc\uc131\uc758 3\ubd84\uae30 D\ub7a8 \ub9e4\ucd9c\uc740 728\uc5b5 \ub2ec\ub7ec, \ub0b8\ub4dc \ub9e4\ucd9c\uc740 280\uc5b5 \ub2ec\ub7ec\ub2e4. \ud574\uc11d: \ud604\uc7ac \uc774\uc775\uc740 \uba54\ubaa8\ub9ac \ubc18\ub3c4\uccb4(D\ub7a8=\ub370\uc774\ud130\ub97c \uc784\uc2dc \uc800\uc7a5\ud558\ub294 \uce69, \ub0b8\ub4dc=\uc804\uc6d0\uc774 \uaebc\uc838\ub3c4 \uc800\uc7a5\ud558\ub294 \uce69, HBM=AI \uac00\uc18d\uae30\uc6a9 \uace0\ub300\uc5ed\ud3ed \uc801\uce35 D\ub7a8) \ud310\ub9e4\uac00 \uc88c\uc6b0\ud558\uace0, \uc2a4\ub9c8\ud2b8\ud3f0(MX)\u00b7\ub514\uc2a4\ud50c\ub808\uc774\ub294 \ubcf4\uc870 \ucd95\uc774\ub2e4.", "verified": true, "source_ids": [64, 65, 66], "independent_sources": 3, "fully_verified": true, "reason": null, "evidence": [{"source_id": 64, "quote": "The DS Division posted KRW 147.1 trillion in consolidated revenue and KRW 106.5 trillion in operating profit", "check": "verified"}, {"source_id": 65, "quote": "The ramp-up in HBM4 shipments drove up its average selling price (ASP), lifting revenue by 19.4% QoQ to $72.8 billion.", "check": "verified"}, {"source_id": 66, "quote": "Samsung\u2019s revenue climbed 21.4% QoQ to reach US$28 billion.", "check": "verified"}]}, "competitors": {"label": "\uacbd\uc7c1\uae30\uc5c5 2\uacf3\uacfc \ucc28\uc774", "conclusion": "\uc0ac\uc2e4: D\ub7a8\uc5d0\uc11c\ub294 SK\ud558\uc774\ub2c9\uc2a4(3\ubd84\uae30 \ub9e4\ucd9c \uc57d 553\uc5b5 \ub2ec\ub7ec, \uc810\uc720\uc728 28.7%)\uc640 \ub9c8\uc774\ud06c\ub860(397.5\uc5b5 \ub2ec\ub7ec, 20.6%)\uc774 \uc8fc\uc694 \uacbd\uc7c1\uc0ac\uc774\uace0, \uc2a4\ub9c8\ud2b8\ud3f0\uc5d0\uc11c\ub294 \uc560\ud50c\uc774 \ub9e4\ucd9c \uc810\uc720\uc728 50%\ub85c \uc0bc\uc131(19%)\uc744 \ud06c\uac8c \uc55e\uc120\ub2e4. \ud574\uc11d: \uba54\ubaa8\ub9ac\uc5d0\uc11c\ub294 \uaddc\ubaa8 1\uc704\uc9c0\ub9cc SK\ud558\uc774\ub2c9\uc2a4\uac00 \uac00\uaca9 \uc0c1\uc2b9\ud3ed(ASP)\uacfc \uc131\uc7a5\ub960\uc5d0\uc11c \uc55e\uc11c \uaca9\ucc28\ub97c \uc881\ud788\uace0 \uc788\uace0, \uc2a4\ub9c8\ud2b8\ud3f0\uc740 \ucd9c\ud558\ub7c9 1\uc704\u00b7\uc218\uc775\uc131\uc740 \uc560\ud50c \uc6b0\uc704 \uad6c\uc870\ub2e4.", "verified": true, "source_ids": [65, 68], "independent_sources": 2, "fully_verified": true, "reason": null, "evidence": [{"source_id": 65, "quote": "Meanwhile, Micron''s revenue increased 10.4% QoQ to $39.75 billion, although its market share declined slightly to 20.6%.", "check": "verified"}, {"source_id": 65, "quote": "SK hynix ranked second, with third-quarter revenue rising 43.4% QoQ to nearly $55.34 billion", "check": "verified"}, {"source_id": 68, "quote": "Samsung ranked second with a 19% revenue share, with revenues up 14% YoY", "check": "verified"}]}, "edge": {"label": "\uadf8 \uae30\uc5c5\ub9cc\uc758 \uc7a5\uc810\uacfc \ud604\uc7ac \uc758\ubbf8", "conclusion": "\uc0ac\uc2e4: \uc0bc\uc131\uc740 HBM\uc758 \ubc14\ub2e5 \ub85c\uc9c1 \ub2e4\uc774(base die)\ub97c \uc790\uccb4 \ud30c\uc6b4\ub4dc\ub9ac\uc5d0\uc11c \ub9cc\ub4e4\uc5b4 \ud30c\uc6b4\ub4dc\ub9ac \uc2e4\uc801\ub3c4 \uac1c\uc120\ub410\uace0, \ubcf4\ub3c4\uc5d0 \ub530\ub974\uba74 \uacbd\uc7c1\uc0ac\ub294 \uc774 \ub2e4\uc774\ub97c TSMC\uc5d0 \ub9e1\uae34\ub2e4. TrendForce\ub294 \uc62c\ud574 \ucd08 HBM4 \uac80\uc99d \uc9c4\ucc99\uc5d0\uc11c \uc0bc\uc131\uc774 \uc55e\uc120\ub2e4\uace0 \ubd24\ub2e4. \ud574\uc11d: \uba54\ubaa8\ub9ac\u00b7\ud30c\uc6b4\ub4dc\ub9ac\u00b7\uc2a4\ub9c8\ud2b8\ud3f0\uc744 \ud55c \ud68c\uc0ac\uac00 \ubaa8\ub450 \uac00\uc9c4 \uc218\uc9c1\uacc4\uc5f4\ud654\uac00 HBM4 \uad6d\uba74\uc5d0\uc11c \uc2e4\uc81c \ub9e4\ucd9c\ub85c \uc774\uc5b4\uc9c0\ub294 \uc810\uc774 \ud604\uc7ac \uc758\ubbf8 \uc788\ub294 \uc7a5\uc810\uc774\ub2e4. \ub2e4\ub9cc Igor''s Lab \uae30\uc0ac\ub294 \ubc1c\ud589\uc77c\uc774 \ud45c\uc2dc\ub418\uc9c0 \uc54a\uc544 \ubcf4\uc870 \uadfc\uac70\ub85c\ub9cc \uc4f4\ub2e4.", "verified": true, "source_ids": [64, 67, 72], "independent_sources": 3, "fully_verified": true, "reason": null, "evidence": [{"source_id": 64, "quote": "The Foundry Business experienced a notable revenue and earnings improvement on HBM base-die sales growth", "check": "verified"}, {"source_id": 67, "quote": "Samsung currently leads in terms of validation progress", "check": "verified"}, {"source_id": 72, "quote": "While competitors such as SK hynix and Micron are expected to have their logic base dies manufactured by TSMC", "check": "restricted"}]}, "cost_structure": {"label": "\ube44\uc6a9\uad6c\uc870", "conclusion": "\uc0ac\uc2e4: 3\ubd84\uae30 \uc2dc\uc124\ud22c\uc790\ub294 29\uc870 \uc6d0, 2026\ub144 \uc5f0\uac04\uc740 \uc57d 84.4\uc870 \uc6d0\uc73c\ub85c \uc608\uc0c1\ub41c\ub2e4. \ud574\uc11d: \ubc18\ub3c4\uccb4\ub294 \uacf5\uc7a5\u00b7\uc7a5\ube44 \ud22c\uc790\uc640 \uac10\uac00\uc0c1\uac01(\uc124\ube44 \uad6c\uc785\ube44\ub97c \uc5ec\ub7ec \ud574\uc5d0 \ub098\ub220 \ube44\uc6a9 \ucc98\ub9ac)\uc774 \ud070 \uace0\uc815\ube44 \uc0b0\uc5c5\uc774\ub77c \uac00\uaca9\uc774 \uc624\ub97c \ub54c \uc774\uc775\uc774 \ud06c\uac8c \ub298\uace0, \ub0b4\ub9b4 \ub54c \ud06c\uac8c \uc904\uc5b4\ub4e0\ub2e4. \uadf8\ub7ec\ub098 \ub9e4\ucd9c\uc6d0\uac00\u00b7\uac10\uac00\uc0c1\uac01\ube44\u00b7\uc5f0\uad6c\uac1c\ubc1c\ube44\uc758 \uc2e4\uc81c \uaddc\ubaa8\uc640 \ube44\uc911\uc740 \uc774\ubc88\uc5d0 \ub3c5\ub9bd \ucd9c\ucc98\ub85c \ud655\uc778\ud558\uc9c0 \ubabb\ud574 \ubbf8\ud655\uc778\uc73c\ub85c \ub454\ub2e4.", "verified": false, "source_ids": [64, 71], "independent_sources": 2, "fully_verified": false, "reason": "\uc791\uc131\uc790 \ud655\uc778 \ud45c\uc2dc \uc5c6\uc74c"}, "cost_durability": {"label": "\ube44\uc6a9\uad6c\uc870\u00b7\ud604\uae08\ud750\ub984 \uc9c0\uc18d\uc131", "conclusion": "\uc0ac\uc2e4: KB\uc99d\uad8c \ubd84\uc11d\uc744 \uc778\uc6a9\ud55c \ubcf4\ub3c4\uc5d0 \ub530\ub974\uba74 2027\ub144 \uba54\ubaa8\ub9ac \uc0dd\uc0b0\ub7c9\uc758 \uc57d 80%\uac00 \uc7a5\uae30\uacf5\uae09\uacc4\uc57d\uc73c\ub85c \ud655\ubcf4\ub410\uace0, \ud68c\uc0ac\ub294 \ud575\uc2ec \uace0\uac1d\uacfc \uc7a5\uae30\uacf5\uae09\uacc4\uc57d 10\uac74\uc744 \ub9fa\uc5c8\ub2e4\uace0 \ubc1d\ud614\ub2e4. \ud55c\ud3b8 \ube14\ub8f8\ubc84\uadf8\ub294 \ub300\uaddc\ubaa8 \ud22c\uc790\uac00 \ucda9\ubd84\ud55c \uc218\uc775\uc744 \ub0bc\uc9c0\uc5d0 \ub300\ud55c \uc758\ubb38\uc744 \uc9c0\uc801\ud588\ub2e4. \ud574\uc11d: \uc7a5\uae30\uacc4\uc57d\uc740 \ub9e4\ucd9c \uac00\uc2dc\uc131\uc744 \ub192\uc774\uc9c0\ub9cc, \uc601\uc5c5\ud604\uae08\ud750\ub984 \ub300\ube44 \uc2dc\uc124\ud22c\uc790 \uaddc\ubaa8\uc640 \uc789\uc5ec\ud604\uae08\ud750\ub984\uc740 \uc774\ubc88\uc5d0 \ud655\uc778\ud558\uc9c0 \ubabb\ud588\uace0 \uacc4\uc57d \uac00\uaca9 \uc870\uac74\ub3c4 \uacf5\uac1c\ub418\uc9c0 \uc54a\uc544 \uc9c0\uc18d\uc131\uc740 \ubbf8\ud655\uc778\uc73c\ub85c \ub454\ub2e4.", "verified": false, "source_ids": [70, 71], "independent_sources": 2, "fully_verified": false, "reason": "\uc791\uc131\uc790 \ud655\uc778 \ud45c\uc2dc \uc5c6\uc74c"}, "customers": {"label": "B2B/B2C\uc640 \uace0\uac1d \uad6c\ub9e4 \uc774\uc720", "conclusion": "\uc0ac\uc2e4: \uba54\ubaa8\ub9ac\ub294 B2B\ub85c, 3\ubd84\uae30 D\ub7a8 \uacc4\uc57d\uac00\uaca9 \uc0c1\uc2b9\uc740 \ubd81\ubbf8 \ud074\ub77c\uc6b0\ub4dc \uc11c\ube44\uc2a4 \uae30\uc5c5(CSP)\uc758 \uc11c\ubc84\uc6a9 \uba54\ubaa8\ub9ac(RDIMM) \ucd94\uac00 \uc8fc\ubb38\uc774 \uc774\ub04c\uc5c8\ub2e4. \uc2a4\ub9c8\ud2b8\ud3f0\uc740 B2C\ub85c, \ucd9c\ud558\ub7c9 \uc810\uc720\uc728 22%\ub85c 1\uc704\ub97c \uc720\uc9c0\ud588\ub2e4. \ud574\uc11d: \uae30\uc5c5 \uace0\uac1d\uc740 AI \uc11c\ubc84 \uc99d\uc124\uc5d0 \ud544\uc694\ud55c \ubb3c\ub7c9\uc744 \uc548\uc815\uc801\uc73c\ub85c \ud655\ubcf4\ud558\ub824\uace0, \uc18c\ube44\uc790\ub294 \ud50c\ub798\uadf8\uc2ed \uc704\uc8fc\uc758 \uc81c\ud488\uad70 \ub54c\ubb38\uc5d0 \uad6c\ub9e4\ud55c\ub2e4. \uba54\ubaa8\ub9ac \ube44\uc6a9 \uc0c1\uc2b9\uc774 \uc2a4\ub9c8\ud2b8\ud3f0 \ub9c8\uc9c4\uc5d0\ub294 \ubd80\ub2f4\uc774\ub2e4.", "verified": false, "source_ids": [64, 65, 68], "independent_sources": 3, "fully_verified": false, "reason": "AI \uadfc\uac70 \uac80\uc0ac \uc2e4\ud328: \uc778\uc6a9 \ubb38\uc7a5\uc774 \uc6d0\ubb38\uc5d0\uc11c \ud655\uc778\ub418\uc9c0 \uc54a\uc74c(\ucd9c\ucc98 #68)", "evidence": [{"source_id": 65, "quote": "North American CSPs placed additional RDIMM orders, becoming the quarter''s primary driver of contract price increases.", "check": "verified"}, {"source_id": 68, "quote": "Global smartphone revenue grew 3% YoY in Q3 2026 to $114 billion, despite a steep 19% YoY decline in shipments.", "check": "mismatch"}, {"source_id": 64, "quote": "Earnings increased QoQ with an improved flagship sales mix, but declined YoY due to cost pressures.", "check": "verified"}]}, "market_position": {"label": "\uc2dc\uc7a5\uc9c0\uc704\u00b7\uc810\uc720\uc728 \uc804\ub7b5\u00b7\uc2e4\ud6a8\uc131", "conclusion": "\uc0ac\uc2e4: 3\ubd84\uae30 D\ub7a8(37.8%)\uacfc \ub0b8\ub4dc(27.9%) \ubaa8\ub450 \ub9e4\ucd9c 1\uc704\uc9c0\ub9cc \ub450 \uc2dc\uc7a5 \ubaa8\ub450 \uc810\uc720\uc728\uc740 \uc18c\ud3ed \ud558\ub77d\ud588\ub2e4. \uc2a4\ub9c8\ud2b8\ud3f0\uc740 Counterpoint\uac00 2026\ub144 \ucd9c\ud558\ub7c9 1\uc704 \uc7ac\ud0c8\ud658\uc744 \uc804\ub9dd\ud588\ub2e4. \ud574\uc11d: \uaddc\ubaa8 1\uc704\ub294 \uc720\uc9c0\ud558\uace0 \uc788\uc73c\ub098 \uacbd\uc7c1\uc0ac \uc131\uc7a5\uc774 \ub354 \ube68\ub77c \uc810\uc720\uc728 \ubc29\uc5b4\uac00 \uacfc\uc81c\uc774\uace0, HBM4 \ud310\ub9e4 \ud655\ub300\uac00 \uc810\uc720\uc728 \uc804\ub7b5\uc758 \uc2e4\ud6a8\uc131\uc744 \uac00\ub97c \ubcc0\uc218\ub2e4.", "verified": true, "source_ids": [65, 66, 69], "independent_sources": 3, "fully_verified": true, "reason": null, "evidence": [{"source_id": 65, "quote": "Samsung retained its leading position in the third quarter.", "check": "verified"}, {"source_id": 65, "quote": "Its market share, however, edged down to 37.8%.", "check": "verified"}, {"source_id": 66, "quote": "However, because its competitors expanded at a faster pace, Samsung\u2019s market share dropped slightly to 27.9%.", "check": "verified"}, {"source_id": 69, "quote": "\uc0bc\uc131\uc804\uc790 \ucd9c\ud558\ub7c9\uc740 2026\ub144 \uc57d 0.8% \uc131\uc7a5\ud574 \uc2dc\uc7a5 \uc804\uccb4\uc758 \ud558\ub77d\ud3ed\uacfc \ub69c\ub837\ud558\uac8c \ub300\ube44\ub418\ub294 \uc131\uacfc\ub97c \ub0bc \uc804\ub9dd\uc774\ub2e4.", "check": "verified"}]}, "switching_cost": {"label": "\uace0\uac1d \uc804\ud658\ube44\uc6a9\uacfc \uacbd\uc7c1\uc0ac \ub300\ube44 \uc21c\uc704 \ucd94\ub860", "conclusion": "\uc0ac\uc2e4: HBM4\ub294 \uc5d4\ube44\ub514\uc544 \ub4f1 \uace0\uac1d\uc758 \uc5ec\ub7ec \ub2e8\uacc4 \uac80\uc99d(\ud004\ud14c\uc2a4\ud2b8)\uc744 \uac70\uccd0\uc57c \uacf5\uae09\ud560 \uc218 \uc788\uace0, \uc0bc\uc131\uc740 \ub2e4\ub144(\ucd5c\ub300 5\ub144) \uc7a5\uae30\uacc4\uc57d\uc744 \ub9fa\uace0 \uc788\ub2e4. \ud574\uc11d: \uac80\uc99d \ud1b5\uacfc \ud6c4\uc5d0\ub294 \uace0\uac1d\uc774 \uacf5\uae09\uc0ac\ub97c \ubc14\uafb8\ub824\uba74 \uc7ac\uac80\uc99d \uc2dc\uac04\uacfc \ube44\uc6a9\uc774 \ub4e4\uc5b4 \uc804\ud658\ube44\uc6a9\uc774 \ub192\ub2e4. \ubc94\uc6a9 D\ub7a8\u00b7\ub0b8\ub4dc\ub294 \ud45c\uc900\ud488\uc774\ub77c \uc804\ud658\ube44\uc6a9\uc774 \ub0ae\ub2e4. \uc21c\uc704 \ucd94\ub860: HBM \uc804\ud658\ube44\uc6a9(\uace0\uac1d \uace0\ucc29) \uce21\uba74\uc5d0\uc11c \ub9e4\uc9c4 \uae30\uac04\uc774 \ub354 \uae34 SK\ud558\uc774\ub2c9\uc2a4\uac00 1\uc704, \uc0bc\uc131 2\uc704, \ub9c8\uc774\ud06c\ub860 3\uc704\ub85c \ubcf8\ub2e4(\ucd94\ub860).", "verified": false, "source_ids": [67, 70, 71], "independent_sources": 3, "fully_verified": false, "reason": "AI \uadfc\uac70 \uac80\uc0ac \uc2e4\ud328: \uc778\uc6a9 \ubb38\uc7a5\uc774 \uc6d0\ubb38\uc5d0\uc11c \ud655\uc778\ub418\uc9c0 \uc54a\uc74c(\ucd9c\ucc98 #67)", "evidence": [{"source_id": 67, "quote": "SK hynix continues to advance steadily and is likely to retain a competitive edge in bit allocation.", "check": "mismatch"}, {"source_id": 70, "quote": "five-year contracts with global technology companies covering 70 percent of Samsung''s planned", "check": "verified"}, {"source_id": 71, "quote": "Samsung said its HBM was sold out only through next year.", "check": "verified"}]}, "news": {"label": "\ucd5c\uadfc \uae0d\uc815\u00b7\ubd80\uc815 \ub274\uc2a4", "conclusion": "\uae0d\uc815: 3\ubd84\uae30 \uba54\ubaa8\ub9ac \uc0ac\uc5c5\uc774 \ub2e4\uc2dc \uc0ac\uc0c1 \ucd5c\ub300 \ubd84\uae30 \uc2e4\uc801\uc744 \ub0c8\uace0, HBM4 \ud310\ub9e4\uac00 \uc804 \ubd84\uae30 \ub300\ube44 3\ubc30\ub85c \ub298\uc5c8\ub2e4. \ubd80\uc815: \uc804\uc0bc\ub178\uac00 \ubc18\ub3c4\uccb4 \ubd80\ubb38 \ud2b9\ubcc4\uacbd\uc601\uc131\uacfc\uae09 \ud569\uc758\uc5d0 \ubc18\ub300\ud574 \uc7ac\ud611\uc0c1\uc744 \uc694\uad6c\ud558\uace0 \uc9c0\uae09\uae08\uc9c0 \uac00\ucc98\ubd84\u00b7\uc18c\uc1a1\uc744 \uc608\uace0\ud588\uc73c\uba70, \ub300\uaddc\ubaa8 \ud22c\uc790 \ub300\ube44 \uc8fc\uc8fc\ud658\uc6d0 \uaddc\ubaa8\uc5d0 \ub300\ud55c \uc758\ubb38\uc774 \uc81c\uae30\ub410\ub2e4. \ud574\uc11d: \uc2e4\uc801 \ubaa8\uba58\ud140\uc740 \uac15\ud558\uc9c0\ub9cc \ub178\uc0ac \uac08\ub4f1\uacfc \ud22c\uc790 \ud68c\uc218 \ubb38\uc81c\uac00 \ubd80\uc815 \uc694\uc778\uc774\ub2e4.", "verified": true, "source_ids": [64, 71, 73], "independent_sources": 3, "fully_verified": true, "reason": null, "evidence": [{"source_id": 64, "quote": "The Memory Business achieved another record-breaking quarter", "check": "verified"}, {"source_id": 71, "quote": "there''s a genuine question mark over how much actually comes back to investors", "check": "verified"}, {"source_id": 73, "quote": "\uc804\uc0bc\ub178\ub294 \ud2b9\ubcc4\uacbd\uc601\uc131\uacfc\uae09 \uc9c0\uae09\uc744 \ub9c9\uc544\ub2ec\ub77c\ub294 \uac00\ucc98\ubd84\uc744 \ubc95\uc6d0\uc5d0 \uc2e0\uccad\ud558\uace0, \ud544\uc694\ud558\uba74 \ud68c\uc0ac \uce21\uc744 \uc0c1\ub300\ub85c \ud569\uc758 \uc870\ud56d\uc758 \ud6a8\ub825\uc744 \ub2e4\ud22c\ub294 \uc18c\uc1a1\ub3c4 \uc81c\uae30\ud560 \ubc29\uce68\uc774\ub2e4.", "check": "verified"}]}}','[]',0,'관찰 보류',0,5,'["\ud655\uc778\ub41c \ud56d\ubaa9 5\uac1c(8\uac1c \uc774\uc0c1 \ud544\uc694)", "\ud575\uc2ec \ud56d\ubaa9 \ubbf8\ud1b5\uacfc: \ube44\uc6a9\uad6c\uc870\u00b7\ud604\uae08\ud750\ub984 \uc9c0\uc18d\uc131, \uace0\uac1d \uc804\ud658\ube44\uc6a9\uacfc \uacbd\uc7c1\uc0ac \ub300\ube44 \uc21c\uc704 \ucd94\ub860", "\uc720\ub3d9\uc131 \ud655\uc778 \uc548 \ub428"]','["DART 2026\ub144 3\ubd84\uae30 \ubd84\uae30\ubcf4\uace0\uc11c\uc5d0\uc11c \ub9e4\ucd9c\uc6d0\uac00\u00b7\uac10\uac00\uc0c1\uac01\ube44\u00b7\uc5f0\uad6c\uac1c\ubc1c\ube44 \uaddc\ubaa8\uc640 \ubd80\ubb38\ubcc4 \ube44\uc911 \ud655\uc778(\ube44\uc6a9\uad6c\uc870)", "DART 3\ubd84\uae30 \ubd84\uae30\ubcf4\uace0\uc11c \ud604\uae08\ud750\ub984\ud45c\uc5d0\uc11c \uc601\uc5c5\ud65c\ub3d9\ud604\uae08\ud750\ub984\uacfc \uc2dc\uc124\ud22c\uc790(CAPEX) \ube44\uad50, \uc789\uc5ec\ud604\uae08\ud750\ub984 \ud655\uc778(\ube44\uc6a9\u00b7\ud604\uae08\ud750\ub984 \uc9c0\uc18d\uc131)", "2027\ub144 1\uc6d4 4\ubd84\uae30 \uc2e4\uc801 \ubc1c\ud45c\uc5d0\uc11c \uc8fc\uc8fc\ud658\uc6d0 \uacc4\ud68d\uacfc 2027\ub144 \uc2dc\uc124\ud22c\uc790 \uac00\uc774\ub358\uc2a4 \ud655\uc778", "\ud68c\uc0ac \uc678 \ub3c5\ub9bd \ucd9c\ucc98(\uc560\ub110\ub9ac\uc2a4\ud2b8 \ub9ac\ud3ec\ud2b8 \uacf5\uac1c \uc694\uc57d \ub4f1)\ub85c \uba54\ubaa8\ub9ac \uc7a5\uae30\uacf5\uae09\uacc4\uc57d\uc758 \uac00\uaca9 \uc870\uac74\u00b7\ubb3c\ub7c9 \ud655\uc778", "\uc804\uc0bc\ub178\uc758 \ud2b9\ubcc4\uacbd\uc601\uc131\uacfc\uae09 \uac00\ucc98\ubd84\u00b7\uc18c\uc1a1 \uc9c4\ud589 \uacb0\uacfc \ud655\uc778"]',0,'ai:claude','2026-12-12 15:53:08.655464');
INSERT INTO "settings" VALUES('schedule','{"pre_brief_time": "08:20", "close_brief_time": "15:50", "settlement_time": "16:10"}','2026-11-26 15:07:26.369223');
INSERT INTO "settings" VALUES('official_full_days','{"days": ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11"]}','2026-12-14 07:02:09.727925');
INSERT INTO "settings" VALUES('notify_cursor','{"alert": 0, "paper": 0, "hyp": 0, "eval": 0, "job": 58, "initialized": true}','2026-12-14 07:30:57.160073');
INSERT INTO "sources" VALUES(1,'https://data-dbg.krx.co.kr/svc/apis/idx/kospi_dd_trd?basDd=20261126','KRX 공식 일별 코스피','KRX','A','krx:IDX:KOSPI:2026-11-26:78dea8c7c742',0,NULL,'2026-11-26 23:50:51.906490','78dea8c7c7421f45606ec058f75b7e045f0eaffec8172304b742648dc3c0448b',NULL,'2026-11-26 23:51:00.515206',NULL,NULL);
INSERT INTO "sources" VALUES(2,'https://data-dbg.krx.co.kr/svc/apis/idx/kosdaq_dd_trd?basDd=20261126','KRX 공식 일별 코스닥','KRX','A','krx:IDX:KOSDAQ:2026-11-26:0f141b0bfd0a',0,NULL,'2026-11-26 23:51:00.505510','0f141b0bfd0a0fc203d6daf26ba878c93da9310dea7278d76cd59b112db67727',NULL,'2026-11-26 23:51:00.516073',NULL,NULL);
INSERT INTO "sources" VALUES(3,'https://fred.stlouisfed.org/series/DGS10','미국 10년 국채 수익률(%, 일별, FRED DGS10)','FRED','B','fred:DGS10:2026-11-24',0,NULL,'2026-11-26 23:51:00.761588',NULL,NULL,'2026-11-26 23:51:00.761769',NULL,NULL);
INSERT INTO "sources" VALUES(4,'https://fred.stlouisfed.org/series/DGS2','미국 2년 국채 수익률(%, 일별, FRED DGS2)','FRED','B','fred:DGS2:2026-11-24',0,NULL,'2026-11-26 23:51:00.982060',NULL,NULL,'2026-11-26 23:51:00.982230',NULL,NULL);
INSERT INTO "sources" VALUES(5,'https://fred.stlouisfed.org/series/SP500','S&P 500 지수(FRED SP500, 종가)','FRED','B','fred:SP500:2026-11-24',0,NULL,'2026-11-26 23:51:01.184306',NULL,NULL,'2026-11-26 23:51:01.184477',NULL,NULL);
INSERT INTO "sources" VALUES(6,'https://fred.stlouisfed.org/series/NASDAQCOM','나스닥 종합지수(FRED NASDAQCOM, 종가)','FRED','B','fred:NASDAQCOM:2026-11-25',0,NULL,'2026-11-26 23:51:01.407723',NULL,NULL,'2026-11-26 23:51:01.407895',NULL,NULL);
INSERT INTO "sources" VALUES(7,'https://fred.stlouisfed.org/series/DCOILWTICO','WTI 원유 현물가격(달러/배럴, FRED DCOILWTICO)','FRED','B','fred:DCOILWTICO:2026-11-24',0,NULL,'2026-11-26 23:51:01.587475',NULL,NULL,'2026-11-26 23:51:01.587687',NULL,NULL);
INSERT INTO "sources" VALUES(8,'https://data-dbg.krx.co.kr/svc/apis/idx/kospi_dd_trd?basDd=20261127','KRX 공식 일별 코스피','KRX','A','krx:IDX:KOSPI:2026-11-27:59ea7a29117c',0,NULL,'2026-11-29 23:40:55.024498','59ea7a29117ca67009f780516d84b8a2d09cea86747bf3f4b9749085e75a2644',NULL,'2026-11-29 23:40:59.422665',NULL,NULL);
INSERT INTO "sources" VALUES(9,'https://data-dbg.krx.co.kr/svc/apis/idx/kosdaq_dd_trd?basDd=20261127','KRX 공식 일별 코스닥','KRX','A','krx:IDX:KOSDAQ:2026-11-27:14ff083a03cf',0,NULL,'2026-11-29 23:40:59.407142','14ff083a03cfcb24486026daa4ddcde198aad356acc6ac4f11036978be821f5a',NULL,'2026-11-29 23:40:59.423241',NULL,NULL);
INSERT INTO "sources" VALUES(10,'https://fred.stlouisfed.org/series/DGS10','미국 10년 국채 수익률(%, 일별, FRED DGS10)','FRED','B','fred:DGS10:2026-11-25',0,NULL,'2026-11-29 23:40:59.727365',NULL,NULL,'2026-11-29 23:40:59.727482',NULL,NULL);
INSERT INTO "sources" VALUES(11,'https://fred.stlouisfed.org/series/DGS2','미국 2년 국채 수익률(%, 일별, FRED DGS2)','FRED','B','fred:DGS2:2026-11-25',0,NULL,'2026-11-29 23:41:00.029544',NULL,NULL,'2026-11-29 23:41:00.029666',NULL,NULL);
INSERT INTO "sources" VALUES(12,'https://fred.stlouisfed.org/series/SP500','S&P 500 지수(FRED SP500, 종가)','FRED','B','fred:SP500:2026-11-25',0,NULL,'2026-11-29 23:41:00.580170',NULL,NULL,'2026-11-29 23:41:00.580296',NULL,NULL);
INSERT INTO "sources" VALUES(13,'https://fred.stlouisfed.org/series/NASDAQCOM','나스닥 종합지수(FRED NASDAQCOM, 종가)','FRED','B','fred:NASDAQCOM:2026-11-27',0,NULL,'2026-11-29 23:41:00.883749',NULL,NULL,'2026-11-29 23:41:00.883868',NULL,NULL);
INSERT INTO "sources" VALUES(14,'https://fred.stlouisfed.org/series/DCOILWTICO','WTI 원유 현물가격(달러/배럴, FRED DCOILWTICO)','FRED','B','fred:DCOILWTICO:2026-11-24',0,NULL,'2026-11-29 23:41:01.145765',NULL,NULL,'2026-11-29 23:41:01.145887',NULL,NULL);
INSERT INTO "sources" VALUES(15,'https://data-dbg.krx.co.kr/svc/apis/idx/kospi_dd_trd?basDd=20261130','KRX 공식 일별 코스피','KRX','A','krx:IDX:KOSPI:2026-11-30:f383fd63c088',0,NULL,'2026-11-30 23:56:36.234511','f383fd63c0885c67d3b1cf5f72009b8ce708392af43dacdee25c93d1257e472a',NULL,'2026-11-30 23:56:41.257337',NULL,NULL);
INSERT INTO "sources" VALUES(16,'https://data-dbg.krx.co.kr/svc/apis/idx/kosdaq_dd_trd?basDd=20261130','KRX 공식 일별 코스닥','KRX','A','krx:IDX:KOSDAQ:2026-11-30:e44a6c2d6ae4',0,NULL,'2026-11-30 23:56:41.241871','e44a6c2d6ae4e30bd0f6bed392d1ac438d6a64dad34ba4164b7f2eacf7ee740e',NULL,'2026-11-30 23:56:41.258045',NULL,NULL);
INSERT INTO "sources" VALUES(17,'https://fred.stlouisfed.org/series/DGS10','미국 10년 국채 수익률(%, 일별, FRED DGS10)','FRED','B','fred:DGS10:2026-11-27',0,NULL,'2026-11-30 23:56:41.492800',NULL,NULL,'2026-11-30 23:56:41.492949',NULL,NULL);
INSERT INTO "sources" VALUES(18,'https://fred.stlouisfed.org/series/DGS2','미국 2년 국채 수익률(%, 일별, FRED DGS2)','FRED','B','fred:DGS2:2026-11-27',0,NULL,'2026-11-30 23:56:41.646458',NULL,NULL,'2026-11-30 23:56:41.646616',NULL,NULL);
INSERT INTO "sources" VALUES(19,'https://fred.stlouisfed.org/series/SP500','S&P 500 지수(FRED SP500, 종가)','FRED','B','fred:SP500:2026-11-27',0,NULL,'2026-11-30 23:56:41.846554',NULL,NULL,'2026-11-30 23:56:41.846701',NULL,NULL);
INSERT INTO "sources" VALUES(20,'https://fred.stlouisfed.org/series/NASDAQCOM','나스닥 종합지수(FRED NASDAQCOM, 종가)','FRED','B','fred:NASDAQCOM:2026-11-27',0,NULL,'2026-11-30 23:56:42.076055',NULL,NULL,'2026-11-30 23:56:42.076254',NULL,NULL);
INSERT INTO "sources" VALUES(21,'https://fred.stlouisfed.org/series/DCOILWTICO','WTI 원유 현물가격(달러/배럴, FRED DCOILWTICO)','FRED','B','fred:DCOILWTICO:2026-11-24',0,NULL,'2026-11-30 23:56:42.273124',NULL,NULL,'2026-11-30 23:56:42.273279',NULL,NULL);
INSERT INTO "sources" VALUES(22,'https://data-dbg.krx.co.kr/svc/apis/idx/kospi_dd_trd?basDd=20261203','KRX 공식 일별 코스피','KRX','A','krx:IDX:KOSPI:2026-12-03:7d69ba28b03c',0,NULL,'2026-12-04 00:48:50.326541','7d69ba28b03c977114fd8496bdc9f3f23e5bfd0f5f5880d0a6231b1b37865834',NULL,'2026-12-04 00:48:54.820164',NULL,NULL);
INSERT INTO "sources" VALUES(23,'https://data-dbg.krx.co.kr/svc/apis/idx/kosdaq_dd_trd?basDd=20261203','KRX 공식 일별 코스닥','KRX','A','krx:IDX:KOSDAQ:2026-12-03:ad44dbeb1989',0,NULL,'2026-12-04 00:48:54.810889','ad44dbeb19899928ffe19e76078f47f1a6447f0410b99f49c95b0cf930c39319',NULL,'2026-12-04 00:48:54.820911',NULL,NULL);
INSERT INTO "sources" VALUES(24,'https://fred.stlouisfed.org/series/DGS10','미국 10년 국채 수익률(%, 일별, FRED DGS10)','FRED','B','fred:DGS10:2026-12-02',0,NULL,'2026-12-04 00:48:55.051648',NULL,NULL,'2026-12-04 00:48:55.051784',NULL,NULL);
INSERT INTO "sources" VALUES(25,'https://fred.stlouisfed.org/series/DGS2','미국 2년 국채 수익률(%, 일별, FRED DGS2)','FRED','B','fred:DGS2:2026-12-02',0,NULL,'2026-12-04 00:48:55.578645',NULL,NULL,'2026-12-04 00:48:55.578781',NULL,NULL);
INSERT INTO "sources" VALUES(26,'https://fred.stlouisfed.org/series/SP500','S&P 500 지수(FRED SP500, 종가)','FRED','B','fred:SP500:2026-12-02',0,NULL,'2026-12-04 00:48:55.806764',NULL,NULL,'2026-12-04 00:48:55.806900',NULL,NULL);
INSERT INTO "sources" VALUES(27,'https://fred.stlouisfed.org/series/NASDAQCOM','나스닥 종합지수(FRED NASDAQCOM, 종가)','FRED','B','fred:NASDAQCOM:2026-12-02',0,NULL,'2026-12-04 00:48:56.018438',NULL,NULL,'2026-12-04 00:48:56.018576',NULL,NULL);
INSERT INTO "sources" VALUES(28,'https://fred.stlouisfed.org/series/DCOILWTICO','WTI 원유 현물가격(달러/배럴, FRED DCOILWTICO)','FRED','B','fred:DCOILWTICO:2026-12-01',0,NULL,'2026-12-04 00:48:56.396650',NULL,NULL,'2026-12-04 00:48:56.396783',NULL,NULL);
INSERT INTO "sources" VALUES(29,'https://data-dbg.krx.co.kr/svc/apis/idx/kospi_dd_trd?basDd=20261204','KRX 공식 일별 코스피','KRX','A','krx:IDX:KOSPI:2026-12-04:aca8fe65b9f8',0,NULL,'2026-12-07 04:05:58.168691','aca8fe65b9f8037dfe9c42b9ceff665ca06ce3839f30ee22913b1bf1c7bd1c7a',NULL,'2026-12-07 04:06:01.911313',NULL,NULL);
INSERT INTO "sources" VALUES(30,'https://data-dbg.krx.co.kr/svc/apis/idx/kosdaq_dd_trd?basDd=20261204','KRX 공식 일별 코스닥','KRX','A','krx:IDX:KOSDAQ:2026-12-04:b571b333f9a5',0,NULL,'2026-12-07 04:06:01.899245','b571b333f9a517303eafaed130c7fa93f57548fb69e9188ba68252dfc6e131f8',NULL,'2026-12-07 04:06:01.911886',NULL,NULL);
INSERT INTO "sources" VALUES(31,'https://fred.stlouisfed.org/series/DGS10','미국 10년 국채 수익률(%, 일별, FRED DGS10)','FRED','B','fred:DGS10:2026-12-03',0,NULL,'2026-12-07 04:06:02.282983',NULL,NULL,'2026-12-07 04:06:02.283103',NULL,NULL);
INSERT INTO "sources" VALUES(32,'https://fred.stlouisfed.org/series/DGS2','미국 2년 국채 수익률(%, 일별, FRED DGS2)','FRED','B','fred:DGS2:2026-12-03',0,NULL,'2026-12-07 04:06:02.564785',NULL,NULL,'2026-12-07 04:06:02.564905',NULL,NULL);
INSERT INTO "sources" VALUES(33,'https://fred.stlouisfed.org/series/SP500','S&P 500 지수(FRED SP500, 종가)','FRED','B','fred:SP500:2026-12-03',0,NULL,'2026-12-07 04:06:02.813352',NULL,NULL,'2026-12-07 04:06:02.813472',NULL,NULL);
INSERT INTO "sources" VALUES(34,'https://fred.stlouisfed.org/series/NASDAQCOM','나스닥 종합지수(FRED NASDAQCOM, 종가)','FRED','B','fred:NASDAQCOM:2026-12-04',0,NULL,'2026-12-07 04:06:03.113027',NULL,NULL,'2026-12-07 04:06:03.113143',NULL,NULL);
INSERT INTO "sources" VALUES(35,'https://fred.stlouisfed.org/series/DCOILWTICO','WTI 원유 현물가격(달러/배럴, FRED DCOILWTICO)','FRED','B','fred:DCOILWTICO:2026-12-01',0,NULL,'2026-12-07 04:06:03.523979',NULL,NULL,'2026-12-07 04:06:03.524099',NULL,NULL);
INSERT INTO "sources" VALUES(36,'https://data-dbg.krx.co.kr/svc/apis/idx/kospi_dd_trd?basDd=20261207','KRX 공식 일별 코스피','KRX','A','krx:IDX:KOSPI:2026-12-07:9a0a62d2b976',0,NULL,'2026-12-08 08:03:59.919049','9a0a62d2b9763689fb16df0340a6d67c97bb6869cfce014b1b653d481fd1a3d6',NULL,'2026-12-08 08:04:06.207580',NULL,NULL);
INSERT INTO "sources" VALUES(37,'https://data-dbg.krx.co.kr/svc/apis/idx/kosdaq_dd_trd?basDd=20261207','KRX 공식 일별 코스닥','KRX','A','krx:IDX:KOSDAQ:2026-12-07:e01939ff7cc6',0,NULL,'2026-12-08 08:04:06.199560','e01939ff7cc68d29548829f94c38fa559187d22a5e6b62d39c8088d9170bf363',NULL,'2026-12-08 08:04:06.208475',NULL,NULL);
INSERT INTO "sources" VALUES(38,'https://fred.stlouisfed.org/series/DGS10','미국 10년 국채 수익률(%, 일별, FRED DGS10)','FRED','B','fred:DGS10:2026-12-04',0,NULL,'2026-12-08 08:04:06.530400',NULL,NULL,'2026-12-08 08:04:06.530550',NULL,NULL);
INSERT INTO "sources" VALUES(39,'https://fred.stlouisfed.org/series/DGS2','미국 2년 국채 수익률(%, 일별, FRED DGS2)','FRED','B','fred:DGS2:2026-12-04',0,NULL,'2026-12-08 08:04:06.744781',NULL,NULL,'2026-12-08 08:04:06.744928',NULL,NULL);
INSERT INTO "sources" VALUES(40,'https://fred.stlouisfed.org/series/SP500','S&P 500 지수(FRED SP500, 종가)','FRED','B','fred:SP500:2026-12-07',0,NULL,'2026-12-08 08:04:06.971250',NULL,NULL,'2026-12-08 08:04:06.971397',NULL,NULL);
INSERT INTO "sources" VALUES(41,'https://fred.stlouisfed.org/series/NASDAQCOM','나스닥 종합지수(FRED NASDAQCOM, 종가)','FRED','B','fred:NASDAQCOM:2026-12-07',0,NULL,'2026-12-08 08:04:07.299670',NULL,NULL,'2026-12-08 08:04:07.299818',NULL,NULL);
INSERT INTO "sources" VALUES(42,'https://fred.stlouisfed.org/series/DCOILWTICO','WTI 원유 현물가격(달러/배럴, FRED DCOILWTICO)','FRED','B','fred:DCOILWTICO:2026-12-01',0,NULL,'2026-12-08 08:04:07.626217',NULL,NULL,'2026-12-08 08:04:07.626377',NULL,NULL);
INSERT INTO "sources" VALUES(43,'https://data-dbg.krx.co.kr/svc/apis/idx/kospi_dd_trd?basDd=20261208','KRX 공식 일별 코스피','KRX','A','krx:IDX:KOSPI:2026-12-08:12359034b7ac',0,NULL,'2026-12-09 07:32:44.486892','12359034b7ac0b3280fc1664cc0a110f3e80b3d3992d702872f5bb2ca9d7a3ac',NULL,'2026-12-09 07:32:52.950342',NULL,NULL);
INSERT INTO "sources" VALUES(44,'https://data-dbg.krx.co.kr/svc/apis/idx/kosdaq_dd_trd?basDd=20261208','KRX 공식 일별 코스닥','KRX','A','krx:IDX:KOSDAQ:2026-12-08:03cdac7c3f47',0,NULL,'2026-12-09 07:32:52.944554','03cdac7c3f47c3c4348582e752aacd672c585af54a70a939dabe7562a43ac9ff',NULL,'2026-12-09 07:32:52.951231',NULL,NULL);
INSERT INTO "sources" VALUES(45,'https://fred.stlouisfed.org/series/DGS10','미국 10년 국채 수익률(%, 일별, FRED DGS10)','FRED','B','fred:DGS10:2026-12-07',0,NULL,'2026-12-09 07:32:53.338957',NULL,NULL,'2026-12-09 07:32:53.339120',NULL,NULL);
INSERT INTO "sources" VALUES(46,'https://fred.stlouisfed.org/series/DGS2','미국 2년 국채 수익률(%, 일별, FRED DGS2)','FRED','B','fred:DGS2:2026-12-07',0,NULL,'2026-12-09 07:32:55.188500',NULL,NULL,'2026-12-09 07:32:55.188702',NULL,NULL);
INSERT INTO "sources" VALUES(47,'https://fred.stlouisfed.org/series/SP500','S&P 500 지수(FRED SP500, 종가)','FRED','B','fred:SP500:2026-12-07',0,NULL,'2026-12-09 07:32:55.708483',NULL,NULL,'2026-12-09 07:32:55.708687',NULL,NULL);
INSERT INTO "sources" VALUES(48,'https://fred.stlouisfed.org/series/NASDAQCOM','나스닥 종합지수(FRED NASDAQCOM, 종가)','FRED','B','fred:NASDAQCOM:2026-12-08',0,NULL,'2026-12-09 07:32:56.065203',NULL,NULL,'2026-12-09 07:32:56.065368',NULL,NULL);
INSERT INTO "sources" VALUES(49,'https://fred.stlouisfed.org/series/DCOILWTICO','WTI 원유 현물가격(달러/배럴, FRED DCOILWTICO)','FRED','B','fred:DCOILWTICO:2026-12-01',0,NULL,'2026-12-09 07:32:56.405121',NULL,NULL,'2026-12-09 07:32:56.405289',NULL,NULL);
INSERT INTO "sources" VALUES(50,'https://data-dbg.krx.co.kr/svc/apis/idx/kospi_dd_trd?basDd=20261209','KRX 공식 일별 코스피','KRX','A','krx:IDX:KOSPI:2026-12-09:cf472d091619',0,NULL,'2026-12-10 11:09:27.061770','cf472d091619d7dc1a80a3ee1027ac4bf05871c1053853763f28d1f44ca7a46b',NULL,'2026-12-10 11:09:33.183994',NULL,NULL);
INSERT INTO "sources" VALUES(51,'https://data-dbg.krx.co.kr/svc/apis/idx/kosdaq_dd_trd?basDd=20261209','KRX 공식 일별 코스닥','KRX','A','krx:IDX:KOSDAQ:2026-12-09:3d3aa44dec7b',0,NULL,'2026-12-10 11:09:33.175520','3d3aa44dec7beabc194f81ec93c6d344309901f5bd69351a96849909deed9d8e',NULL,'2026-12-10 11:09:33.184849',NULL,NULL);
INSERT INTO "sources" VALUES(52,'https://fred.stlouisfed.org/series/DGS10','미국 10년 국채 수익률(%, 일별, FRED DGS10)','FRED','B','fred:DGS10:2026-12-08',0,NULL,'2026-12-10 11:09:33.694654',NULL,NULL,'2026-12-10 11:09:33.694866',NULL,NULL);
INSERT INTO "sources" VALUES(53,'https://fred.stlouisfed.org/series/DGS2','미국 2년 국채 수익률(%, 일별, FRED DGS2)','FRED','B','fred:DGS2:2026-12-08',0,NULL,'2026-12-10 11:09:34.095997',NULL,NULL,'2026-12-10 11:09:34.096164',NULL,NULL);
INSERT INTO "sources" VALUES(54,'https://fred.stlouisfed.org/series/SP500','S&P 500 지수(FRED SP500, 종가)','FRED','B','fred:SP500:2026-12-08',0,NULL,'2026-12-10 11:09:35.056359',NULL,NULL,'2026-12-10 11:09:35.056523',NULL,NULL);
INSERT INTO "sources" VALUES(55,'https://fred.stlouisfed.org/series/NASDAQCOM','나스닥 종합지수(FRED NASDAQCOM, 종가)','FRED','B','fred:NASDAQCOM:2026-12-09',0,NULL,'2026-12-10 11:09:35.839997',NULL,NULL,'2026-12-10 11:09:35.840179',NULL,NULL);
INSERT INTO "sources" VALUES(56,'https://fred.stlouisfed.org/series/DCOILWTICO','WTI 원유 현물가격(달러/배럴, FRED DCOILWTICO)','FRED','B','fred:DCOILWTICO:2026-12-08',0,NULL,'2026-12-10 11:09:36.491633',NULL,NULL,'2026-12-10 11:09:36.491837',NULL,NULL);
INSERT INTO "sources" VALUES(57,'https://data-dbg.krx.co.kr/svc/apis/idx/kospi_dd_trd?basDd=20261210','KRX 공식 일별 코스피','KRX','A','krx:IDX:KOSPI:2026-12-10:21f4839945d2',0,NULL,'2026-12-11 12:01:07.414735','21f4839945d260540072f2b69979d81257fa506edc58051247181c47c8794c47',NULL,'2026-12-11 12:01:13.818290',NULL,NULL);
INSERT INTO "sources" VALUES(58,'https://data-dbg.krx.co.kr/svc/apis/idx/kosdaq_dd_trd?basDd=20261210','KRX 공식 일별 코스닥','KRX','A','krx:IDX:KOSDAQ:2026-12-10:e4a403ef51f4',0,NULL,'2026-12-11 12:01:13.809992','e4a403ef51f49f1dec724da8cf0ff3e2b995a3d2bcd0f3bd380de7a8d1223e36',NULL,'2026-12-11 12:01:13.819172',NULL,NULL);
INSERT INTO "sources" VALUES(59,'https://fred.stlouisfed.org/series/DGS10','미국 10년 국채 수익률(%, 일별, FRED DGS10)','FRED','B','fred:DGS10:2026-12-09',0,NULL,'2026-12-11 12:01:17.830657',NULL,NULL,'2026-12-11 12:01:17.830824',NULL,NULL);
INSERT INTO "sources" VALUES(60,'https://fred.stlouisfed.org/series/DGS2','미국 2년 국채 수익률(%, 일별, FRED DGS2)','FRED','B','fred:DGS2:2026-12-09',0,NULL,'2026-12-11 12:01:23.310900',NULL,NULL,'2026-12-11 12:01:23.311066',NULL,NULL);
INSERT INTO "sources" VALUES(61,'https://fred.stlouisfed.org/series/SP500','S&P 500 지수(FRED SP500, 종가)','FRED','B','fred:SP500:2026-12-09',0,NULL,'2026-12-11 12:01:29.008299',NULL,NULL,'2026-12-11 12:01:29.008493',NULL,NULL);
INSERT INTO "sources" VALUES(62,'https://fred.stlouisfed.org/series/NASDAQCOM','나스닥 종합지수(FRED NASDAQCOM, 종가)','FRED','B','fred:NASDAQCOM:2026-12-10',0,NULL,'2026-12-11 12:01:33.665596',NULL,NULL,'2026-12-11 12:01:33.665763',NULL,NULL);
INSERT INTO "sources" VALUES(63,'https://fred.stlouisfed.org/series/DCOILWTICO','WTI 원유 현물가격(달러/배럴, FRED DCOILWTICO)','FRED','B','fred:DCOILWTICO:2026-12-08',0,NULL,'2026-12-11 12:01:34.056134',NULL,NULL,'2026-12-11 12:01:34.056300',NULL,NULL);
INSERT INTO "sources" VALUES(64,'https://news.samsung.com/global/samsung-electronics-announces-third-quarter-2026-results','Samsung Electronics Announces Third Quarter 2026 Results','Samsung Newsroom','A','samsung-3q26',1,'2026-10-29 08:00:00.000000','2026-12-12 15:40:00.000000',NULL,NULL,'2026-12-12 15:52:55.297372','c20261213-005930-ir3q','ai:claude');
INSERT INTO "sources" VALUES(65,'https://www.trendforce.com/presscenter/news/20261201-13333.html','3Q26 global DRAM industry revenue (TrendForce press release)','TrendForce','B','trendforce-dram-3q26',0,'2026-12-01 00:00:00.000000','2026-12-12 15:41:00.000000',NULL,NULL,'2026-12-12 15:52:55.298856','c20261213-005930-tfdram','ai:claude');
INSERT INTO "sources" VALUES(66,'https://www.trendforce.com/presscenter/news/20261202-13336.html','3Q26 top five NAND Flash suppliers revenue (TrendForce press release)','TrendForce','B','trendforce-nand-3q26',0,'2026-12-02 00:00:00.000000','2026-12-12 15:42:00.000000',NULL,NULL,'2026-12-12 15:52:55.299544','c20261213-005930-tfnand','ai:claude');
INSERT INTO "sources" VALUES(67,'https://www.trendforce.com/presscenter/news/20260213-12929.html','HBM4 validation expected in 2Q26; three major suppliers poised to shape NVIDIA supply landscape','TrendForce','B','trendforce-hbm4-validation-2026',0,'2026-02-13 00:00:00.000000','2026-12-12 15:43:00.000000',NULL,NULL,'2026-12-12 15:52:55.300118','c20261213-005930-tfhbm4','ai:claude');
INSERT INTO "sources" VALUES(68,'https://counterpointresearch.com/de/insights/global-smartphone-revenue-defies-shipment-slump-rising-3-yoy','Global smartphone revenue defies shipment slump, rising 3% YoY (Q3 2026)','Counterpoint Research','B','counterpoint-sp-rev-3q26',0,'2026-11-03 00:00:00.000000','2026-12-12 15:44:00.000000',NULL,NULL,'2026-12-12 15:52:55.300653','c20261213-005930-cpq3','ai:claude');
INSERT INTO "sources" VALUES(69,'https://counterpointresearch.com/ko/insights/global-smartphone-market-to-fall-14-percent-in-2026-as-samsung-to-retake-number-1-position','2026년 글로벌 스마트폰 출하량 14% 감소 전망, 삼성전자 1위 재탈환 전망','Counterpoint Research','B','counterpoint-sp-forecast-2026',0,'2026-08-22 05:00:00.000000','2026-12-12 15:45:00.000000',NULL,NULL,'2026-12-12 15:52:55.301200','c20261213-005930-cpfcst','ai:claude');
INSERT INTO "sources" VALUES(70,'https://www.koreaherald.com/article/10908650','Samsung''s 2027 memory output already 80% booked: KB Securities','The Korea Herald','C','kbsec-samsung-lta-202610',0,'2026-10-20 13:50:00.000000','2026-12-12 15:46:00.000000',NULL,NULL,'2026-12-12 15:52:55.301769','c20261213-005930-khlta','ai:claude');
INSERT INTO "sources" VALUES(71,'https://www.taipeitimes.com/News/biz/archives/2026/10/30/2003866840','Samsung raises spending to 60% after AI chips sell out (Bloomberg)','Taipei Times / Bloomberg','C','bloomberg-samsung-3q26-analysis',0,'2026-10-30 00:00:00.000000','2026-12-12 15:47:00.000000',NULL,NULL,'2026-12-12 15:52:55.302308','c20261213-005930-ttbbg','ai:claude');
INSERT INTO "sources" VALUES(72,'https://www.igorslab.de/en/samsung-is-one-of-the-first-providers-of-hbm4-for-nvidias-vera-rubin-ai-platform/','Samsung is one of the first providers of HBM4 for Nvidia''s Vera Rubin AI platform','Igor''s Lab','C','igorslab-samsung-hbm4',0,NULL,'2026-12-12 15:48:00.000000',NULL,NULL,'2026-12-12 15:52:55.302810','c20261213-005930-igorhbm4','ai:claude');
INSERT INTO "sources" VALUES(73,'https://news.mtn.co.kr/article/2026120610473473491','삼성전자 전삼노, 반도체 특별성과급 재협상 요구…DX 중심 개편','머니투데이방송(MTN)','C','mtn-union-202612',0,'2026-12-06 10:50:00.000000','2026-12-12 15:49:00.000000',NULL,NULL,'2026-12-12 15:52:55.303339','c20261213-005930-mtnunion','ai:claude');
INSERT INTO "sources" VALUES(74,'https://data-dbg.krx.co.kr/svc/apis/idx/kospi_dd_trd?basDd=20261211','KRX 공식 일별 코스피','KRX','A','krx:IDX:KOSPI:2026-12-11:55b1f5b49f1f',0,NULL,'2026-12-13 23:31:04.515345','55b1f5b49f1f9a09f6f11bfc5972b18250ba671e7d82c1870551649544f5f6de',NULL,'2026-12-13 23:31:13.177583',NULL,NULL);
INSERT INTO "sources" VALUES(75,'https://data-dbg.krx.co.kr/svc/apis/idx/kosdaq_dd_trd?basDd=20261211','KRX 공식 일별 코스닥','KRX','A','krx:IDX:KOSDAQ:2026-12-11:c09a623cedc2',0,NULL,'2026-12-13 23:31:13.173791','c09a623cedc2b1b492b50e9e07c4d81bc58a3e3f1a0a34e978075e4a701c7a43',NULL,'2026-12-13 23:31:13.178295',NULL,NULL);
INSERT INTO "sources" VALUES(76,'https://fred.stlouisfed.org/series/DGS10','미국 10년 국채 수익률(%, 일별, FRED DGS10)','FRED','B','fred:DGS10:2026-12-10',0,NULL,'2026-12-13 23:31:13.515566',NULL,NULL,'2026-12-13 23:31:13.515700',NULL,NULL);
INSERT INTO "sources" VALUES(77,'https://fred.stlouisfed.org/series/DGS2','미국 2년 국채 수익률(%, 일별, FRED DGS2)','FRED','B','fred:DGS2:2026-12-10',0,NULL,'2026-12-13 23:31:13.736289',NULL,NULL,'2026-12-13 23:31:13.736425',NULL,NULL);
INSERT INTO "sources" VALUES(78,'https://fred.stlouisfed.org/series/SP500','S&P 500 지수(FRED SP500, 종가)','FRED','B','fred:SP500:2026-12-11',0,NULL,'2026-12-13 23:31:14.097030',NULL,NULL,'2026-12-13 23:31:14.097174',NULL,NULL);
INSERT INTO "sources" VALUES(79,'https://fred.stlouisfed.org/series/NASDAQCOM','나스닥 종합지수(FRED NASDAQCOM, 종가)','FRED','B','fred:NASDAQCOM:2026-12-11',0,NULL,'2026-12-13 23:31:14.377909',NULL,NULL,'2026-12-13 23:31:14.378084',NULL,NULL);
INSERT INTO "sources" VALUES(80,'https://fred.stlouisfed.org/series/DCOILWTICO','WTI 원유 현물가격(달러/배럴, FRED DCOILWTICO)','FRED','B','fred:DCOILWTICO:2026-12-08',0,NULL,'2026-12-13 23:31:14.605472',NULL,NULL,'2026-12-13 23:31:14.605609',NULL,NULL);
COMMIT;
