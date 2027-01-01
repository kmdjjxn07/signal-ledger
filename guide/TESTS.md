# 테스트 목록과 결과

실행: `python -m pytest -q` (2027-01-01, Python 3 · Linux) → **186 passed** (테스트 188개; PyYAML이 없으면 워크플로 테스트 2개는 건너뜀)

(2026-11-24 첫 작성 때는 91개. 그 뒤 추가된 테스트는 맨 아래 '2026-12 추가' 절에 모았습니다.)

모든 테스트는 임시 SQLite에 합성 데이터만 넣고, 네트워크는 가짜 응답(httpx.MockTransport)·가짜 AI·가짜 시계로 대체합니다.
따라서 '실제 KRX/DART/네이버/Gemini 응답과 호환되는지'는 이 테스트로 증명되지 않습니다(guide/PROVIDERS.md의 probe로 확인).

## test_calendar_money.py (7개)

금액 정수·비용 올림, 휴장·특별 거래시간·임시휴장, 캘린더 미확인 시 거래일 판단 거부

- `test_trade_cost_rounds_up_integer`
- `test_pct_change_decimal`
- `test_parse_krw_rejects_decimal`
- `test_unknown_year_is_not_trading`
- `test_weekday_holiday_weekend`
- `test_special_hours_and_closure`
- `test_add_trading_days_skips_holidays_and_stops_at_unknown`

## test_providers.py (10개)

공급자 오류(빈 응답·인증 실패·접근 거부·리다이렉트·네트워크) 구분, 원본 시장·세션·시각 검증, NXT/장외 가격 차단, DART 기업코드 매핑·타사 공시 제거, ETF 공시 미연결, 공식 가격 중복 방지·정정 보존·실패가 성공값을 덮지 않음, 휴장/미발행 구분, 비밀 파라미터 제거

- `test_krx_not_configured_without_key`
- `test_krx_distinguishes_empty_auth_forbidden_network`
- `test_krx_parses_rows_and_rejects_wrong_date`
- `test_krx_index_scaled`
- `test_secret_params_stripped_from_logged_url`
- `test_dart_corp_codes_and_other_company_filtered`
- `test_naver_validation_rules`
- `test_naver_disabled_by_default`
- `test_official_sync_dedupe_correction_and_failure_preserves`
- `test_etf_not_linked_to_disclosures`

## test_briefings_macro.py (8개)

archive 보존, scheduled/published 전환, 지연된 개장 전 작업이 발행본을 덮지 않음, 필수 수치 미검증 시 보류, 휴장일 종가 복제 금지, D등급 사실 발행 차단, 분기 전망 판 append

- `test_pre_brief_publishes_facts_and_creates_scheduled_close`
- `test_pre_brief_without_facts_is_withheld`
- `test_delayed_pre_job_does_not_reset_published_close`
- `test_close_brief_withheld_without_official_and_published_with`
- `test_close_brief_skips_holiday_without_copying`
- `test_archive_keeps_versions_and_publish_validation`
- `test_macro_revisions_append_and_quarter`
- `test_macro_revision_requires_sources_and_preserves_history`

## test_research_hypotheses.py (12개)

독립 근거(재전재·기업자료) 계산, 연구 gate·ETF 차단, 후보 1개, 점수 분류, 가설 고정 필드 불변, 발행 gate(D등급·Exploration·수급·거시·최신 연구·활성 한도), 통계 분모·보합·보류·추적 중, 평가 사건 append-only

- `test_research_gate_independent_sources`
- `test_company_claims_count_once`
- `test_research_requires_next_checks_when_failing_and_blocks_etf`
- `test_passed_research_becomes_single_candidate`
- `test_classify_scores`
- `test_issue_and_immutability`
- `test_issue_rejections`
- `test_issue_requires_latest_research_and_limits`
- `test_active_and_exploration_limits`
- `test_evaluation_hit_flat_pending_and_status`
- `test_statistics_denominators`
- `test_evaluation_events_append_only`

## test_paper.py (11개)

config 잠금, 공급자 미연결=운영 오류(판단 없음), 전체 즉시 체결 흐름과 liveExecutionVerified, 결정 전 가격 차단, 120초 창 만료·이월 없음, 체결가 재검증 취소, 단일 executionOwner, 종료·폐기 실험 거래 차단·재활성화 금지, 원장 append-only·변조 탐지, 정수·현금·비중·손실설계, 정산·기간 연장 금지·평균·산출 대기, 실험별 자본 분리

- `test_register_validates_and_locks_on_first_decision`
- `test_missing_providers_is_ops_error_not_decision`
- `test_full_immediate_fill_and_live_verification`
- `test_pre_decision_price_rejected_then_first_eligible_used`
- `test_window_expiry_no_carry_over`
- `test_revalidation_at_fill_price_cancels`
- `test_single_execution_owner_and_terminal_block`
- `test_paper_events_append_only`
- `test_chain_detects_tampering`
- `test_risk_rules`
- `test_settlement_verified_pending_and_average`

## test_jobs_web_portability.py (15개)

작업 멱등성·잠금·재시도 한도·캘린더 기반 예약, 로그인·CSRF·같은 출처·XSS·비밀값 비노출·보안 헤더, 실제 브라우저 흐름(favicon) 로그인 회귀, 미연결 표시, 빈 상태를 0으로 표시하지 않음, 보유종목 정정 이력·공식 평가, import 멱등성·소급 통계 금지, 백업 복구 검증·훼손 탐지

- `test_job_slot_idempotent_and_lock`
- `test_job_failure_retry_limit`
- `test_due_slots_respect_calendar_and_settings`
- `test_due_slots_special_open_delays_paper_engine` — 10시 개장일(2027-01-04 등)엔 9시대 모의 엔진을 돌리지 않음
- `test_holiday_publishes_withheld_close_brief_without_waiting` — 휴장일에 직전 거래일 자료가 들어오면 보류된 마감 브리핑을 다음 거래일까지 안 기다리고 한 번 발행(거래일엔 기존대로)
- `test_auth_required`
- `test_login_rejects_bad_password_and_csrf`
- `test_all_pages_render_and_secrets_hidden`
- `test_post_requires_csrf_and_same_origin`
- `test_xss_escaped`
- `test_unconfigured_quote_shows_connection_needed`
- `test_empty_states_not_zero`
- `test_holdings_append_only_and_valuation`
- `test_briefs_import_dry_run_then_idempotent`
- `test_backup_and_restore_verification`
- `test_job_run_records_distinguish_registration_from_success`
- `test_login_survives_extra_requests_between_form_and_submit`

## 공개 모드(GitHub Actions + 공개 저장소) — `tests/test_public_mode.py`

| 테스트 | 확인하는 것 |
|---|---|
| `test_state_dump_excludes_private_rows_and_roundtrips` | 공개 상태 파일에 계정·세션·보유종목·원본 응답·잠금 행이 없음, 기록 없는 종목 가격 제외, 같은 DB → 같은 파일, 복원 후 기록 보존 |
| `test_scrub_removes_secret_values` | 오류 문구 등에 섞인 비밀값을 공개 파일에서 가림 |
| `test_paper_chain_survives_state_roundtrip` | 저장→복원 후에도 모의운용 해시 체인 검증 통과 |
| `test_inbox_atomic_per_file_with_ref_sources` | 제출 파일 단위 전부 반영/전부 거부, `ref:` 출처 참조, 허용 안 된 명령·깨진 JSON·중복 참조 이름 거부, 처리 결과 기록 |
| `test_unknown_ref_rejected` | 없는 참조·잘못된 출처 표기 거부 |
| `test_editor_mode_queues_instead_of_writing` | 편집기 모드: DB는 그대로, 미리 검사 통과한 입력만 제출 파일 생성, 대기 중 ref 사용 가능, 공개 원장 작업 실행 차단 |
| `test_direct_mode_still_applies` | 직접 모드는 같은 명령 코드로 바로 반영 |
| `test_static_site_has_no_private_or_write_elements` | 공개 사이트에 폼·관리·보유종목·비밀값·절대경로 링크 없음, 모든 화면 면책 문구, 재생성 시 변경 없음 |
| `test_provider_tables_encrypted_in_public_state` | 종목·KRX 가격·시세 표는 열쇠 없이는 저장 거부, 공개 파일에 평문 없음, 틀린 열쇠·열쇠 없음 복원 거부, 같은 내용이면 다시 쓰지 않음 |
| `test_ci_refuses_krx_without_state_key` | KRX 키만 있고 SL_STATE_KEY가 없으면 실행 자체를 멈춤 |
| `test_gen_key_is_usable` | gen-key로 만든 열쇠로 암호화·복호화 |
| `test_alembic_ini_is_ascii_for_korean_windows` | 한국어 Windows(cp949)에서 init-db가 깨지지 않도록 설정 파일은 영문만 |
| `test_static_app_refuses_private_paths` | 공개 사이트 생성용 앱은 보유종목·관리·로그인·실시간 시세 경로를 404로 거부 |

추가로 작성 환경에서 `python -m app.ci run`을 제출 파일과 함께 두 번 실행해(키 없음) 반영·거부, 상태 파일 재현성
(두 번째 실행 변경 0), 공개 사이트 링크 이동, `local-refresh`의 계정·보유종목 보존을 확인했습니다.
실제 GitHub 서버에서의 실행과 KRX·DART·네이버 실제 응답은 확인하지 못했습니다.

## AI 자동 조사 제출

| 테스트 | 확인하는 것 |
|---|---|
| `test_ai_research_submission_checks_quotes_and_labels` | author=claude 파일은 ai:claude로 기록·'AI 판단' 표시, 운영 명령 거부, 원문에 없는 인용 → 항목 실패, 원문 대조된 인용이 없으면 실패, 공식기관 아닌 곳의 A등급 → B, 유동성은 시스템 판정 |
| `test_auto_liquidity_uses_official_trading_value` | 유동성 = 직전 KRX 공식 거래대금 10억원 이상 |
| `test_candidates_list_has_no_numbers` | 공개 후보 목록은 순위·코드·이름만(가격·거래대금 숫자 없음), 내용이 같으면 다시 쓰지 않음 |

## 수급·장중 모의투자(KIS)

| 테스트 | 확인하는 것 |
|---|---|
| `test_kis_estimate_and_confirmed_parsing` | 가집계=잠정(KIS_ESTIMATE), 확정=KRX 정규장, 오늘 확정치 없으면 미발표(전일 대체 금지), 토큰 1회 |
| `test_kis_blocks_order_endpoints` | 주문·계좌 API 경로는 요청 전에 거부 |
| `test_kis_error_and_unconfigured` | 토큰 만료 등 오류 → 인증 실패, 키 없으면 미설정 |
| `test_collect_flows_stores_provisional_then_confirmed` | 09:30 전 조회 안 함, 같은 값 재저장 안 함, 잠정·확정 분리 저장 |
| `test_investor_flows_are_encrypted_in_public_state` | 수급 숫자는 공개 상태에 암호문으로만 |
| `test_rule_decider_buys_with_kis_quote_and_stops_out` | AI 판단기 없이 활성 가설로 규칙 매수, KIS 현재가로 즉시 체결, 기본값은 손절선 이탈해도 보유 유지·설정으로 켜면 매도, 해시 체인 정상 |
| `test_kis_observation_outside_session_is_ineligible` | KIS 관측은 거래소 캘린더상 정규장 안에서만 적격 |

## 2026-12 추가 (12/14~12/16 기능)

| 파일 | 테스트 | 확인하는 것 |
|---|---|---|
| test_claude_trader.py | `test_handler_registered` | `paper.decision` 명령이 등록돼 있음 |
| | `test_paper_decision_only_from_claude_file` | Claude 직접 운용 주문은 author=claude 제출 파일로만 |
| | `test_owner_cannot_submit_paper_decision` | 소유자 파일로는 `paper.decision`을 낼 수 없음 |
| | `test_claude_buys_without_hypothesis_and_fills_at_close` | 가설 없이 Claude 판단으로 매수, 그날 KRX 공식 종가로 체결 |
| | `test_sell_fraction_and_one_decision_per_day` | 매도=보유 비율, 하루 한 번만 판단 |
| | `test_full_buy_allowed_and_cash_never_negative` | 풀매수 허용, 현금은 절대 음수가 되지 않음 |
| | `test_rejects_after_cutoff_holiday_and_bad_payload` | 15:20 이후·휴장일·잘못된 내용은 거부 |
| | `test_engine_owned_new_experiment_is_claimed_and_skipped_by_engine` | 첫 판단 전 실험은 Claude가 넘겨받고 규칙 엔진은 건드리지 않음 |
| | `test_portfolio_snapshot_for_scheduled_task` | 예약 작업용 `state/paper_claude.json`(현금·보유·대기 주문) |
| | `test_notify_handles_amount_based_buy_order` | 금액으로 낸 매수 주문도 알림에 '…원어치'로 표시(알림 멈춤 방지) |
| | `test_etf_buy_needs_latest_passing_etf_research` | ETF 매수는 최신 ETF 검증 판이 '통과'일 때만(판 없음·최신 '차단'이면 파일 전체 거부) |
| | `test_etf_fills_and_values_at_krx_official_etf_close` | ETF는 KRX 공식 ETF 일별 종가로 체결·평가(주식 자료만 들어온 날은 대기, 그날 ETF 자료에 없으면 만료) |
| | `test_etf_sell_has_no_transaction_tax_and_verifies` | ETF 매도는 증권거래세 없이 수수료만, 체결 기록에 ETF 표시 → 정산 검증 통과, 마스터와 어긋나면 잡음 |
| test_paper.py | `test_real_cost_model_commission_and_sell_tax` | 수수료 0.0140527%(매수·매도) + 매도세 0.20%, 원 미만 절사 |
| | `test_register_without_limits_uses_auto_and_real_cost` | 종목 수·비중 제한 없이 등록, 실제 비용 모델 사용 |
| | `test_single_candidate_can_take_most_of_cash_in_daily_mode` | 후보 1개면 한 종목에 몰아서 매수(한도 없음) |
| | `test_add_on_buy_when_price_falls_ten_percent` | 가격 손절 없음, 10% 하락 시 남은 현금 절반으로 추가매수 |
| | `test_take_profit_rule_off_by_default_and_sells_when_enabled` | 익절 규칙 기본 꺼짐, 켜면 매도 |
| | `test_without_intraday_quote_engine_runs_daily_close_mode` | 장중 시세 없으면 종가 방식(daily)으로 운영 |
| | `test_daily_close_order_expires_when_day_has_no_close` | 그날 종가가 없으면 주문 만료(추측 체결 없음) |
| | `test_dart_danger_alert_sells_held_position_same_day` | 장중 DART 위험 공시 → 그날 종가 매도 |
| | `test_gather_candidates_flow_optional_and_alert_blocks` | 수급은 선택, 경고 종목은 매수 후보에서 제외 |
| | `test_notify_lists_paper_order_and_fill` | 알림에 모의 주문·체결이 적힘 |
| test_research_hypotheses.py | `test_pass_threshold_is_seven_of_nine_with_core` | 9항목 중 7개 + 핵심 3항목이면 통과, 6개면 관찰 보류 |
| | `test_hold_reason_stats_counts_unverified_items` | 관찰 보류 원인 통계(항목별 미확인 횟수·이유) |
| test_briefings_macro.py | `test_late_close_brief_published_next_morning` | 보류된 마감 브리핑을 다음 날 아침 자료가 오면 발행 |
| test_public_mode.py | `test_catch_up_fills_multiple_missing_days` | 빠진 여러 거래일 KRX 자료를 한꺼번에 받음 |
| | `test_catch_up_refetches_day_with_index_only` | 지수만 받고 종목이 빠진 날은 다시 받음(12/14 실제 사례) |
| | `test_pre_brief_catches_up_previous_official_day` | 개장 전 작업이 직전 거래일 미발표 자료를 다시 받음 |
| | `test_krx_network_error_skips_remaining_calls` | KRX 호출이 시간 초과면 같은 실행의 나머지 호출은 기다리지 않음(12/18 12분 지연) |
| | `test_catch_up_stops_on_network_error_and_etf_probe_skipped` | 연결 실패 시 더 이전 날짜는 다음 실행으로 미룸 |
| | `test_official_retry_slot_only_after_pre_brief_and_when_missing` | 개장 전 작업 뒤에도 직전 거래일 자료가 없을 때만 정시 재시도 |
| | `test_official_retry_job_publishes_late_brief_after_data` | 재시도로 자료가 들어오면 보류된 마감 브리핑을 이어서 발행 |
| | `test_official_retry_reprobes_etf_only_when_pre_brief_probe_inconclusive` | 개장 전 ETF 확인이 연결 문제로 결론 없었을 때만 재시도 작업에서 한 번 더 확인 |
| | `test_auto_liquidity_fetches_previous_day_for_new_code` | 새 종목도 직전 거래일 공식 거래대금으로 유동성 판정 |
| | `test_auto_liquidity_walks_back_when_previous_day_unpublished` | 직전일 미발표면 그 전 거래일로 판정 |
| | `test_candidates_not_overwritten_without_full_market_data` | 전체 시장 자료 없는 실행에서는 후보 목록을 덮어쓰지 않음 |
| | `test_ai_alert_raise_checks_quote_and_downgrades_unverified` | AI 뉴스 경고: 원문 대조, 못 받으면 '주의'로 낮춤, 없는 인용은 거절 |
| test_jobs_web_portability.py | `test_ai_candidate_codes_reads_public_candidates` | DART 감시에 AI 후보 상위 종목 포함 |
| | `test_dart_corp_code_sync_moves_up_when_watched_code_lacks_corp_code` | 감시·AI 후보 중 DART 고유번호 없는 종목(ETF 제외)이 있으면 주간 갱신을 하루 한 번까지 앞당김 |
| test_providers.py | `test_krx_retries_on_timeout` | KRX 시간 초과 시 재시도 |
| test_financials.py | `test_build_and_write_financials` | DART 주요계정으로 `state/financials/<코드>.json` 작성 |
| | `test_render_lines_formats_amounts` | 금액을 읽기 쉬운 단위로 표시 |
| | `test_quote_check_against_dart_api_source` | AI가 인용한 재무 숫자를 DART 원자료와 대조 |
| test_dashboard.py | `test_today_page_shows_dashboard` | 첫 화면 요약 카드·일정·후보·진행 막대 |
| | `test_next_schedule_uses_calendar_only` | 다음 예정 작업: 거래소 캘린더로 확인된 날만, 미등록 연도면 멈추고 이유 표시 |
| | `test_calendar_status_warns_in_december` | 12월에 내년 캘린더 미등록이면 경고 |
| | `test_status_page_shows_upcoming_and_calendar` | 운영 상태 화면에 다음 예정 작업·캘린더 등록 상태 |
| | `test_index_cards_change_and_trading_value` | 코스피·코스닥 카드의 등락·거래대금 |
| | `test_research_progress_uses_latest_version_per_code` | 심층검증 진행 막대는 종목별 최신 판 기준 |
| test_kakao.py | `test_pack_respects_200_chars_and_strips_markdown` | 카카오 메시지 200자 제한·마크다운 제거 |
| | `test_send_refreshes_and_stores_rotated_token_encrypted` | 토큰 갱신, 새 토큰은 암호화 저장 |
| | `test_new_secret_overrides_stored_token` | 새 비밀값이 저장된 토큰보다 우선 |
| | `test_failure_raises_kakao_error` | 전송 실패는 오류로 보고 |
| | `test_ci_sends_connection_check_once` | 연결 확인 메시지는 한 번만 |
| test_notify.py | `test_notify_starts_from_now_then_reports_new` | 알림은 켠 시점부터, 이후 새 일만 보고 |
| | `test_one_bad_paper_event_does_not_block_all_notifications` | 모의투자 사건 하나의 문구 오류가 알림 전체를 막지 않음 |
| test_workflow.py | `test_workflow_never_has_order_paths` | 워크플로에 주문 경로 없음 |
| | `test_pages_deploy_retries_once_on_failure` | 공개 사이트 배포 실패 시 한 번 더 시도 |
| | `test_checkout_uses_latest_main_not_trigger_sha` | 늦게 시작한 실행도 최신 main에서 시작(저장 충돌 방지) |

| test_providers.py | `test_krx_etf_daily_parses_nav_index_and_net_assets` | KRX ETF 일별 자료: NAV·기초지수·순자산 해석, 형식 다른 행은 버림 |
| | `test_krx_etf_daily_missing_fields_and_errors` | ETF 응답 필드 누락·권한 없음·키 없음 구분 |
| | `test_etf_probe_failure_logs_status_without_storing` | ETF 자료를 못 받으면(권한 없음·오류) 기록만 남기고 아무것도 저장 안 함 |
| | `test_etf_probe_saves_rows_on_success` | 개장 전 ETF 자료를 받으면 ETF 일별 표에 저장하고 원본 해시를 기록 |
| | `test_etf_backfill_fills_past_trading_days_only_for_tracked_codes` | ETF 지난 날짜 채우기: 최근 날짜부터 5일씩, 기록 중인 ETF만, 연결 문제면 멈춤, 받아 본 날·바닥(11/26) 앞은 다시 안 감 |
| | `test_etf_backfill_slot_after_pre_brief_while_days_missing` | 개장 전 작업 성공 뒤, 채울 날짜가 남아 있을 때만 정시에 백필 작업 예약 |
| | `test_save_etf_daily_keeps_top_n_and_tracked_append_only` | ETF는 순자산 상위 N개+기록 중인 것만 저장, 같은 내용 재저장 없음, 정정은 새 행 |
| | `test_save_etf_daily_keeps_researched_etf_outside_top_n` | ETF 검증 판이 제출된 ETF는 순자산 상위 밖이어도 저장 |
| test_weekly_report.py | `test_waits_until_friday_close_published_and_pre_brief_done` | 주간 성적표는 금요일 공식 종가 발표·개장 전 작업 성공 뒤에만 |
| | `test_report_separates_paper_and_hypotheses_and_is_written_once` | 모의투자·가설 검증 분리, 주당 한 번·수정 불가, 개별 종가 미기재, 파일 덮어쓰지 않음 |
| | `test_waits_for_pending_close_fill` | 그 주 종가 체결 대기 주문이 있으면 기다림 |
| | `test_unpriced_holding_is_not_guessed` | 공식 종가 없는 보유 종목은 추측하지 않고 '평가 불가' |
| | `test_reports_pages_and_notification` | 공개 사이트 성적표 모음·상세 화면, 발행 알림 |
| | `test_year_end_week_spans_two_years` | 해를 넘는 주(12/28~1/3, 12/31·1/1 휴장): 마지막 거래일 12/30 종가를 기다렸다가 2026-W53으로 발행 |
| test_financials.py | `test_preferred_share_uses_common_corp_code` | 우선주는 이름이 맞을 때만 보통주 회사의 DART 고유번호로 연결(공시 감시) |
| test_public_mode.py | `test_paper_chain_kst_aware_time_survives_roundtrip` | 시각대가 붙은 시각(KST)으로 남긴 모의투자 사건도 저장·복원 뒤 해시 체인 일치 |
| test_financials.py | `test_dart_timeouts_stop_early` | DART가 연달아 시간 초과면 공시 감시·재무 자료 받기의 나머지 호출을 건너뜀 |
| test_financials.py | `test_empty_financials_asked_once_a_day` | DART에 정기보고서가 없는 종목은 재무 자료를 하루 한 번만 다시 물음(시간 초과가 섞이면 다음 실행에 재시도) |
| | `test_paper_chain_accepts_legacy_kst_hash_until_fix_deployed` | 시각대 없이 저장된 '예전 시각 형식' 사건은 날짜와 상관없이 인정, 내용이 바뀌면 여전히 변조로 잡음 |
| test_etf_metrics.py | `test_window_uses_confirmed_trading_days_only` | ETF 계산 기간은 거래소 캘린더로 확인된 거래일만, 미등록 연도는 추측 안 함 |
| | `test_metrics_pass_with_full_data` | 자료가 다 있으면 괴리율·추적오차·유동성 계산·통과, 국내/해외 구분 모르면 괴리율 판정 보류 |
| | `test_metrics_fail_on_large_premium_and_tracking` | 괴리율·추적오차가 기준을 넘으면 불통과(해외형은 1.0% 기준) |
| | `test_missing_day_is_insufficient_not_filled` | 하루라도 빠지면 채우지 않고 '자료 부족' |
| | `test_corrected_row_wins` | 정정값이 있으면 정정본 사용 |
| test_etf_research.py | `test_etf_research_passes_only_with_runner_computed_numbers` | ETF 검증 판은 실행기가 계산한 E2~E4만 쓰고(제출 숫자 무시) 필수 6항목이 모두 되면 통과, 기업 판과 섞지 않음 |
| | `test_etf_research_holds_when_data_short` | 자료가 모자라거나 없으면 '관찰 보류'와 다음 확인 자동 기록(추측해서 채우지 않음) |
| | `test_etf_research_blocks_leverage_inverse_synthetic` | 레버리지·인버스·합성·ETN은 '차단' |
| | `test_etf_research_e1_needs_full_profile_and_small_fund_fails_e7` | E1 구조 정보가 빠지면 미확인(괴리율 판정 보류), 순자산 50억 원 미만이면 E7 불통과 |
| | `test_etf_research_rejects_non_etf_and_command_routes_by_kind` | 일반 종목엔 ETF 판 불가, `research.submit`의 `kind: "etf"`로만 ETF 판, 기업 경로는 계속 ETF 차단 |
| test_etf_hypotheses.py | `test_etf_hypothesis_uses_etf_research_and_official_etf_close` | ETF 가설은 ETF 검증 판에 연결하고 기준가격·판정을 KRX 공식 ETF 종가로(판정일 값 없으면 보류, 고정 필드 불변, 주식 가격으로 정정 불가, 내보내기에 ETF 표시) |
| | `test_etf_hypothesis_rejections` | ETF 검증 판 없음·'차단' 판·더 최근 판 있음·기업 검증 판 번호를 붙이면 발행 거부 |
| | `test_hypothesis_command_links_latest_etf_research` | `hypothesis.issue`에서 ETF는 "latest"면 최신 ETF 검증 판에 연결, 주식 경로는 그대로 |
| test_etf_stock_page.py | `test_etf_stock_page_shows_checks_and_bars` | ETF 종목 화면에 최신 검증 판의 E1~E8 표·괴리율 막대(기준선)·추적오차 막대·ETF 공식 종가 차트, ETF 검증 판만 있어도 공개 사이트에 화면 생성 |
| | `test_etf_stock_page_without_version_or_full_data_does_not_fill` | 검증 판이 없거나 자료가 모자라면 '판정 보류'·빈칸으로 두고 채우지 않음, E1 미확인이면 괴리율 기준선 없음 |
| | `test_non_etf_stock_page_unchanged` | 일반 종목 화면은 그대로 |
| test_paper.py | `test_settle_overdue_settles_pending_next_morning_only_for_past_end_dates` | 종료일이 지난 '정산대기' 실험만 다음 거래일 아침(공식 종가를 받은 뒤) 바로 다시 정산, 종료일 전 실험은 건드리지 않음 |
| test_financials.py | `test_report_candidates_only_reports_that_can_exist` | DART 재무는 기간이 끝나고 공시 여유일(분기 14일·사업보고서 45일)이 지난 보고서만 최근 것부터 물음(1월에 새해 보고서를 묻지 않음) |
| | `test_build_financials_in_january_keeps_previous_annual` | 1월에도 최신 3분기 + 직전 사업보고서 두 개를 받음 |
