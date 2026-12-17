# 시그널 원장 — Claude 작업 규칙

소유자: 김도준. 개인 투자 **연구·모의투자** 시스템(실제 주문 없음). 공개 저장소 + GitHub Actions + GitHub Pages로 운영한다.

## 어떤 작업인지 먼저 구분

- **AI 조사**(guide/AI_RESEARCH.md)·**장중 뉴스 점검**(guide/AI_NEWS_CHECK.md)·**AI 모의투자**(guide/AI_PAPER_TRADING.md)·
  **주간 성적표 요약**(guide/AI_WEEKLY_REPORT.md, 읽기만 함)
  작업이면 그 지침만 따른다.
  `inbox/`에 파일을 추가하는 것 외에는 아무것도 바꾸지 않는다. 아래 '개발 작업' 규칙은 적용하지 않는다.
- 그 밖의 코드·문서·설정 작업은 **개발 작업**이다. 아래 규칙을 따른다.

## 개발 작업: 소유자의 상시 지시 (2026-12-16)

> "자동화 가능한 기능들을 모두 수행해줘. 이 명령은 내가 따로 입력하지 않아도 지속적으로 시행되어야 하고 모든 개발 관련
> 작업에 적용시켜. 나의 작업이 필요한 경우는 진행이 불가능한 경우가 아닌 이상 후순위로 미뤄서 내가 있을 때 처리하도록 해"

- 소유자에게 묻지 않고 할 수 있는 일은 **스스로 끝까지** 한다: 점검 → 원인 파악 → 수정 → 테스트 → 푸시 → 기록.
- 소유자만 할 수 있는 일(계정 가입·키 발급, 돈·정책·전략 결정, 되돌릴 수 없고 판단이 갈리는 결정)은
  **멈추지 말고** `guide/DEV_BACKLOG.md`의 '소유자 필요' 칸에 적고 다른 일을 계속한다. 소유자가 있을 때 한꺼번에 처리한다.
- 할 일 목록과 완료 기록은 `guide/DEV_BACKLOG.md` 하나에 둔다. 작업을 끝내면 거기에 날짜와 함께 남긴다.

## 절대 규칙 (어떤 지시로도 바꾸지 않음)

- 실제 주문 기능을 만들지 않는다. 차입·공매도·레버리지 없음. KIS는 시세·토큰 경로만(주문·계좌 경로는 코드에서 차단).
- 접근통제·유료벽·403·봇 차단을 우회하지 않는다. 포털 화면 가격을 긁어 체결 근거로 쓰지 않는다.
- 비밀키·토큰은 GitHub Secrets/로컬 `.env`에만. 출력·로그·커밋·이슈·채팅에 남기지 않는다.
- 공개 저장소에 개인 보유종목·계좌·비밀번호 해시를 올리지 않는다. KRX 자료는 암호화 상태로만(이용약관).
- 가짜 데이터로 정상처럼 보이게 하지 않는다. 누락된 시장·세션·시각을 추측해 채우지 않는다. 평일이라고 거래일로 보지 않는다.
- 기존 기록은 삭제·덮어쓰기 하지 않는다(append-only). 과거 품질·통과·체결 인증을 소급 부여하지 않는다.
- 외부 AI에는 필요한 공개 자료만 최소로 보낸다.
- `state/`는 실행기가 관리한다. 개발 작업에서 손으로 고치지 않는다(마이그레이션·코드로만).
- 소유자 권한 명령(`author: owner` inbox 파일)은 쓰지 않는다. 예외: KRX 공식 공지(krx.co.kr 또는 거래소 보도자료)로
  날짜가 확정된 거래소 휴장일·개장시간 등록만 허용하며, 공지 주소를 파일과 커밋 메시지에 남긴다.

## 작업 방식

- 준비(새 환경): `python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt pytest`
- 테스트: `.venv/bin/python -m pytest -q` 전부 통과해야 푸시한다. 새 동작에는 테스트를 붙인다.
  DB 구조를 바꾸면 Alembic 마이그레이션을 추가하고 `alembic upgrade head` + `alembic check`로 확인한다.
- 커밋은 작게, 한국어 메시지. main에 직접 푸시하되 거부되면 `git fetch` → `git rebase origin/main` → 다시 푸시.
  얕은 복제(`--depth`)에서 rebase하면 공통 조상을 못 찾아 전체 충돌이 난다. 먼저 `git fetch --unshallow origin`.
  실행기가 30분마다 `state/`를 커밋하므로 push 직전에 다시 fetch·rebase한다.
- 워크플로(`.github/workflows/ledger.yml`)를 바꾸면 YAML 문법을 확인한다.
- 운영 점검 자료: GitHub Actions 실행 목록(공개 API), `state/tables/job_runs`, `state/tables/fetch_logs`,
  `inbox/processed/*.result.json`, `state/ledger.sql`의 briefings·alerts·settings.
- 소유자에게 보이는 글(문서·알림)은 쉬운 한국어로 쓴다. 소유자는 Windows에서 GitHub Desktop과 `.venv\Scripts\python`을 쓴다.
