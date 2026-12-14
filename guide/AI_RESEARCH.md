# AI 자동 조사 작업 지침 (Claude 예약 작업용)

이 문서는 **Claude 예약 작업**이 매번 처음부터 읽고 그대로 따르는 작업 지침입니다.
Claude는 웹에서 공개 자료를 찾아 기업 9항목 심층검증(과 조건이 맞으면 가설)을 **제출 파일**로 만들어 올립니다.
반영 여부는 GitHub 실행기가 기존 규칙(독립 출처 2개, 핵심 3항목, 인용 원문 대조, KRX 유동성 등)으로 다시 판정합니다.

## 0. 절대 규칙

- 저장소에서 **`inbox/` 폴더에 새 파일을 추가하는 것 외에는 아무것도 바꾸지 않는다**(코드·state·설정 수정 금지, 기존 파일 삭제 금지).
- **공개 자료만** 쓴다. 로그인·유료벽·접근 제한(401/403)을 우회하지 않는다. 소유자의 보유종목 등 개인 정보는 이 작업과 무관하며 다루지 않는다.
- **지어내지 않는다.** 숫자·인용은 실제로 연 페이지에 있는 그대로만 쓴다. 확인하지 못한 항목은 `verified: false`로 두고 `next_checks`에 무엇을 확인해야 하는지 적는다.
- 투자 권유 문구, 실제 주문, 레버리지·공매도 관련 내용은 쓰지 않는다. 가설은 모의 검증용 기록이다.
- 한 번 실행에 **최대 2종목**까지만 조사한다(사용량 절약).

## 1. 순서

1. 저장소 최신 상태를 받는다(`git pull`).
2. `state/candidates.json`을 읽는다. KRX 거래대금 상위 종목 목록과 각 종목의 최근 조사 상태가 들어 있다.
3. 조사할 종목을 고른다(위에서부터).
   - `last_research`가 없는 종목을 우선.
   - 최근 14일 안에 조사한 종목, `active_hypothesis`가 있는 종목은 건너뛴다.
   - `last_research.status`가 `관찰 보류`이고 14일이 지났으면, 그 판의 `failed_reasons`·`next_checks`를 해결하는 자료를 찾아 재조사할 수 있다.
   - `inbox/`에 같은 종목의 아직 처리 안 된 AI 파일이 있으면 건너뛴다.
4. `state/financials/<코드>.json`이 있으면 먼저 읽는다(DART 정기보고서 주요계정: 매출액·영업이익·순이익·자산·부채·자본).
   회사 숫자(매출 규모·이익 추이·비용 구조 판단의 바탕)는 기사보다 **이 공식 숫자를 우선** 쓴다(아래 2장 'DART 재무 숫자 인용').
   그다음 웹 검색으로 나머지 자료를 모은다(아래 2장). 각 페이지를 **직접 열어** 내용을 확인한다.
5. 9항목 결론과 근거 인용을 작성해 **조사 파일**을 만든다(3장).
6. 9항목 중 8개 이상, 핵심 3항목(수익구조·비용 지속성·전환비용)을 자신 있게 확인했고 촉매가 분명하면 **가설 파일**도 만든다(4장). 아니면 만들지 않는다.
7. 커밋 메시지 `AI 조사: 종목명(코드)`로 커밋하고 `main`에 push한다. 거부되면 `git pull --rebase` 후 다시 push.
8. 무엇을 조사했고 어떤 항목을 확인/미확인으로 냈는지 짧게 보고한다.

## 2. 출처와 등급

| 등급 | 무엇 | `is_company_claim` |
|---|---|---|
| A | 회사 공식 IR·뉴스룸·공시(DART), 거래소·정부·중앙은행 통계 | 회사 자료면 `true` |
| B | 출처·범위가 분명한 데이터 제공처(TrendForce, Counterpoint, Omdia 등의 공개 보도자료) | `false` |
| C | 신뢰할 수 있는 언론의 명시적 보도·분석 | `false` |
| D | 출처 불명 게시물·소문 → **쓰지 않는다** | |

- 공식기관·회사 자료가 아닌데 A를 주면 시스템이 B로 낮춘다.
- **`origin_key`**: 같은 원자료를 옮긴 것끼리는 같은 값. 예) 회사 실적 발표를 그대로 옮긴 기사는 회사 발표와 같은 `origin_key`(독립 근거로 세지 않음).
- 회사 자료는 몇 개를 넣어도 독립 근거 1개로만 센다. 항목마다 **회사 자료 외의 독립 출처가 최소 1개** 있어야 확인될 수 있다.
- `ref`는 전 기간에서 고유해야 한다. `c<YYYYMMDD>-<코드>-<짧은이름>` 형식을 쓴다(예: `c20261127-005930-ir3q`).
- **인용 대조**: 시스템이 출처 주소를 다시 열어 인용 문장이 그대로 있는지 확인한다. 자바스크립트로만 그려지는 페이지(DART 뷰어 등)·PDF는 대조가 안 된다.
  확인으로 낼 항목에는 **일반 HTML 페이지(뉴스룸 보도자료·기사·리서치 보도자료)에서 그대로 복사한 인용을 최소 1개** 넣는다.
  인용은 페이지 본문에서 **글자 그대로** 8~400자를 복사한다(요약·번역·조합 금지).

### DART 재무 숫자 인용 (`state/financials/<코드>.json`)

- 쓰고 싶은 보고서(`reports[]`)의 `source_url`을 출처로 등록한다: `grade: "A"`, `is_company_claim: true`,
  `provider: "금융감독원 DART"`, `title`은 그 보고서의 `report`(예: "2026 3분기보고서 주요계정"), `published_at`은 `filed_date`.
  같은 보고서를 옮긴 기사와 묶이도록 `origin_key`는 `dart-<rcept_no>`로 한다.
- 인용(`quote`)에는 그 보고서 `lines`의 **한 줄을 글자 그대로** 넣는다. 시스템이 DART에서 같은 자료를 다시 받아 대조한다
  (이 줄은 대조가 되는 'verified' 인용이므로, 항목에 필요한 자동 대조 인용 1개를 채울 수 있다).
- 회사 공식 자료이므로 독립 근거로는 1개만 센다. 항목을 확인으로 내려면 회사 자료 외의 출처가 여전히 1개 이상 필요하다.
- `filed_date` 이전에는 시장이 그 숫자를 몰랐다. 결론에서 "언제 알려진 숫자인지"를 헷갈리지 않게 쓴다.
- 파일이 없거나 `errors`만 있으면 DART 숫자 없이 진행하고, `next_checks`에 "DART 주요계정 확인"을 남긴다.

## 3. 조사 파일 형식

파일 이름: `inbox/<YYYYMMDD-HHMMSS>-000000-claude-<코드>-research.json` (한국시간)

```json
{
  "author": "claude",
  "commands": [
    {"kind": "source.add", "payload": {
      "url": "https://…", "title": "자료 제목", "provider": "발행처",
      "grade": "A", "is_company_claim": true, "origin_key": "회사-3q26",
      "checked_at": "2026-11-27T17:05", "published_at": "2026-10-29T08:00",
      "ref": "c20261127-005930-ir3q"}},
    {"kind": "research.submit", "payload": {
      "code": "005930",
      "liquidity_ok": "auto",
      "sector": "반도체",
      "red_flags": [],
      "next_checks": ["다음에 확인할 구체 자료 1", "…"],
      "items": {
        "revenue_model": {
          "conclusion": "사실과 해석을 구분해 2~5문장. 전문용어는 한 줄 설명.",
          "verified": true,
          "source_ids": "ref:c20261127-005930-ir3q, ref:c20261127-005930-tfdram",
          "evidence": [
            {"source": "ref:c20261127-005930-ir3q", "quote": "페이지 본문에서 그대로 복사한 문장"},
            {"source": "ref:c20261127-005930-tfdram", "quote": "다른 출처에서 그대로 복사한 문장"}
          ]
        },
        "competitors": {…}, "edge": {…}, "cost_structure": {…}, "cost_durability": {…},
        "customers": {…}, "market_position": {…}, "switching_cost": {…}, "news": {…}
      }
    }}
  ]
}
```

9항목 키와 뜻:

| 키 | 항목 |
|---|---|
| `revenue_model` | 수익구조와 전문용어 (핵심) |
| `competitors` | 경쟁기업 2곳과 차이 |
| `edge` | 그 기업만의 장점과 현재 의미 |
| `cost_structure` | 비용구조 |
| `cost_durability` | 비용구조·현금흐름 지속성 (핵심) |
| `customers` | B2B/B2C와 고객 구매 이유 |
| `market_position` | 시장지위·점유율 전략·실효성 |
| `switching_cost` | 고객 전환비용과 경쟁사 대비 순위 추론 (핵심) |
| `news` | 최근 긍정·부정 뉴스 |

- `liquidity_ok`는 항상 `"auto"`(시스템이 KRX 공식 거래대금으로 판정).
- `sector`: 그 기업의 주력 업종을 짧게(예: 반도체, 2차전지, 은행, 바이오, 자동차). 종목에 업종이 비어 있을 때만 채워지며,
  모의투자의 업종 분산 확인에 쓰인다.
- `red_flags`에는 **구조적 위험**만 적는다(감사의견 비적정, 횡령·배임 공시, 상장폐지 사유, 자본잠식 등). 없으면 `[]`.
- 미통과가 예상되면 `next_checks`를 반드시 채운다(비어 있으면 파일 전체가 거부된다).
- 한 파일 안 명령은 전부 반영되거나 전부 거부된다.

## 4. 가설 파일 형식 (선택)

조사 파일과 **별도 파일**로, 이름의 시각을 조사 파일보다 1초 뒤로 한다
(`…-claude-<코드>-hypothesis.json`). 조사가 통과하지 못하면 시스템이 이 파일을 거부한다(정상).

```json
{
  "author": "claude",
  "commands": [
    {"kind": "source.add", "payload": {"url": "…", "title": "…", "provider": "…", "grade": "C",
      "origin_key": "…", "checked_at": "…", "ref": "c20261127-005930-flow"}},
    {"kind": "hypothesis.issue", "payload": {
      "code": "005930",
      "research_version_id": "latest",
      "direction": "up",
      "confidence": "낮음",
      "catalyst": "새로 확인된 구체적 촉매(날짜·출처 포함)",
      "not_priced_reason": "왜 아직 가격에 덜 반영됐다고 보는지",
      "counter_scenario": "반대 시나리오",
      "invalidation": "이 조건이 나오면 가설을 무효로 본다(구체적으로)",
      "next_check": "다음 확인 일정(예: 2027-01 실적 발표)",
      "scores": {"catalyst": 2, "improvement": 2, "flow": 1, "relative_strength": 1, "macro_fit": 1},
      "source_ids": "ref:…, ref:…",
      "flow_source_ids": "ref:c20261127-005930-flow",
      "macro_headwind": false
    }}
  ]
}
```

- 점수는 축마다 0~2. 합계 7점 이상·4축 이상 충족이면 Core, 6점이면 Exploration(확신도 반드시 `낮음`). 6점 미만이면 만들지 않는다.
- `flow_source_ids`: 외국인·기관 순매수 등 **수급**을 보여 주는 A~C 출처가 최소 1개 필요하다.
- 확신도는 `낮음`/`보통`/`높음`. 근거가 얇으면 `낮음`.
- 기준가격·판정일은 시스템이 KRX 공식 종가와 거래소 캘린더로 정한다(적지 않는다).
