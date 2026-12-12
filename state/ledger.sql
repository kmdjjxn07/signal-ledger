-- 시그널 원장 공개 상태 파일. 손으로 고치지 마세요(app/state.py가 생성).

PRAGMA foreign_keys=OFF;
BEGIN TRANSACTION;
CREATE TABLE alembic_version (
	version_num VARCHAR(32) NOT NULL, 
	CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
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
CREATE TABLE investor_flows (
	id INTEGER NOT NULL, 
	code VARCHAR(12) NOT NULL, 
	trading_date DATE NOT NULL, 
	checked_at DATETIME NOT NULL, 
	scope VARCHAR(40) NOT NULL, 
	investor_type VARCHAR(30) NOT NULL, 
	net_value_krw BIGINT NOT NULL, 
	unit VARCHAR(20) NOT NULL, 
	provider VARCHAR(50) NOT NULL, 
	grade VARCHAR(1) NOT NULL, 
	is_provisional BOOLEAN NOT NULL, 
	raw_sha256 VARCHAR(64) NOT NULL, 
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
INSERT INTO "alembic_version" VALUES('0003');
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
INSERT INTO "calendar_exceptions" VALUES(1,'2026-12-25','holiday',NULL,NULL,'https://open.krx.co.kr/contents/MKD/01/0110/01100305/MKD01100305.jsp','공식 휴장일','2026-11-26 15:07:26.350300');
INSERT INTO "calendar_exceptions" VALUES(2,'2026-12-31','holiday',NULL,NULL,'https://open.krx.co.kr/contents/MKD/01/0110/01100305/MKD01100305.jsp','공식 휴장일','2026-11-26 15:07:26.350303');
INSERT INTO "calendar_years" VALUES(2026,1,'https://open.krx.co.kr/contents/MKD/01/0110/01100305/MKD01100305.jsp','2026-11-26 15:07:26.347214','09:00','15:30',NULL);
INSERT INTO "settings" VALUES('schedule','{"pre_brief_time": "08:20", "close_brief_time": "15:50", "settlement_time": "16:10"}','2026-11-26 15:07:26.369223');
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
COMMIT;
