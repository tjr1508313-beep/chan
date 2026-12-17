# 주식 스크리닝 프로젝트 계획서

## 미국 종목 추세선 표시 보강 (2026-12-17)

- [x] 미국 AAPL/NVDA/TSLA 캐시의 OHLC 누락 행으로 세 기준선이 숨겨지는 현상 재현
- [x] 미국/한국 공통 차트 입력을 유효한 OHLC 일봉으로 통일
- [x] 부분 일봉·비정상 값·정렬·빈 데이터 회귀 테스트 추가

## 캐시 게시 100MB 제한 수정 (2026-12-04)

- [x] KR/US Actions 로그에서 gzip 101.14MB/100.28MB 업로드 거절 확인
- [x] 50MiB 분할 gzip + SHA-256 manifest 게시 및 공통 다운로드 구현
- [x] 앱 동기화·US/KR 다운로드·과거 메타 복구 경로 연결
- [x] 분할 복원·구형 형식·누락/손상·전송 오류 시 기존 DB 보존 테스트

## 종목 차트 기준선 (2026-10-31)

- [x] 표시된 일봉의 첫 시가→마지막 종가와 기간 최저가↔최고가 연결
- [x] 최초 차트 화면 배율에서 작은 각의 이등분선을 계산하고 날짜/가격 좌표로 유지
- [x] 미국/한국 공통 상세 차트 적용, 기존 이동평균·ATR·눌림목 선 유지
- [x] 계산 및 기존 테스트 검증
- [x] 실제 브라우저에서 3개 선 표시, 확대 후 이등분선 좌표 고정, 리런 후 유지 검증


## 프로젝트 개요
상대강도(RS) 기반 주식 스크리닝 툴. 지수 대비 강한 종목 상위 N개를 자동 추출하고,
5MA + 9ATR 차트로 빠르게 검토. 미국주식 + 한국주식을 **한 화면**에 위/아래로 표시.

## 자산 확장 로드맵
1. **Phase 1 — 미국주식 MVP** ✅ 완료 (2026-04-21)
2. **Phase 2 — 한국주식** ✅ 구현 완료 (2026-04-28~05-06), 사용자 실사용 중
3. **Phase 3 — 매매일지 통합** (사용자가 직접 루트 폴더 통합)

---

## Phase 1: 미국주식 MVP ✅ 완료 (2026-04-21)

나스닥 / S&P 500 RS Top N 스크리닝. 아래 항목 전부 구현 완료.

- **스켈레톤**: `screening/` 서브패키지 + `screening.py` 진입점, SQLite 캐시
- **데이터**: yfinance(시세/지수/메타) + FDR(종목 리스트), 중국기업 필터 2단계 판정
- **캐시**: SQLite 4테이블(`prices`/`metadata`/`index_prices`/`settings`) + `batch.py` 증분 오케스트레이션
- **필터 5종**: 가격 / 거래대금 / 관리종목 / 중국기업 / 변동성(`(H-L)/prev_close ≥ 50%`)
- **RS 공식**: 단순 비율 `RS = (종목 N일 수익률) / (지수 N일 수익률)`, 기본 20일·슬라이더 5~60일
- **UI**: 사이드바(지수/기간/TopN/필터) + 좌측 랭킹 테이블 + 우측 Plotly 차트(캔들 + 5MA + 9ATR Wilder)
- **한글명**: `data/us_ticker_kr.csv` 수동 매핑

---

## Phase 2: 한국주식 확장 ✅ 구현 완료 (2026-04-28 ~ 2026-05-06)

코스피(`KS11`) / 코스닥(`KQ11`) RS 스크리닝. 미국 코드와 spec dict 로 공통화.

### 확정 사항
- **데이터 소스**: FDR 단일 (`StockListing`, `DataReader`) — pykrx 는 KRX 익명 차단으로 제외
- **거래대금**: `Close × Volume`, 필터 기준 300억 원 이상
- **한글명**: FDR `StockListing.Name` 그대로 사용
- **티커**: 6자리 숫자 → 미국 영문 티커와 자연 분리, 같은 캐시 DB 공유

### 구현 완료 항목
- `data_kr.py` / `batch_kr.py` — 미국과 대칭 구조
- `core.py` 수정 0줄로 KR 데이터 동작 (spec 분기)
- UI: `_render_screening_section` 공통화, session_state `scr_kr_*` 분리
- 모집단 정적 제외: 우선주 / 리츠 / ETF / 스팩 / 외국기업 (`data_kr._apply_universe_filter`)
- 시가총액 필터 ≥ 3,000억 원 (`core.py` 신규 단계 + UI 슬라이더)
- RS 시간 정합성: `screen_filter_by_index_lag` — 종목 캐시 마지막일이 지수보다 뒤처지면 제외
- 분할 자동 감지(미국): `_detect_new_split` — 새 split 발견 시 해당 ticker force 재다운로드
- 비밀번호 잠금 게이트: `auth.py: require_password()` — secrets 미설정 시 자동 비활성

### 보류 항목
- ~~**관리종목/위험종목 필터 데이터 소스**~~ → **해소 (2026-05-21)**: LS증권 REST OpenAPI 로 관리/거래정지/정리매매 제외 적용 (아래 별도 섹션 참고). KIS 대신 LS 채택.

### 잔여 (사용자 몫)
- 사용자 실행 테스트 / 한국 휴장일 점검 (FDR 이 영업일만 반환하므로 큰 이슈 없을 것으로 예상)

---

## 급락 차단 필터 추가 ✅ (2026-05-16)

RS 산출 시점에 직전 1~2일 동안 큰 음봉을 맞은 종목을 매수하지 않도록 필터 추가.

### 규칙
- D-0(오늘) 또는 D-1(어제) 일봉 **종가 하락폭** ≥ 9일 ATR(직전일까지) × `max_atr_drop_multiple` 이면 제외
- 기본 임계값 **2.5배**, 사이드바 슬라이더 1.0~5.0 + 체크박스로 조정/비활성
- 분모는 **그 봉의 직전일까지 ATR9** — 큰 하락이 당일 ATR에 즉시 반영돼 필터가 무력화되는 lookahead bias 회피

### 변경 파일
- `core.py`:
  - `calc_wilder_atr` 를 ui 에서 옮겨 streamlit-free 영역(core)에 배치, public 노출
  - 새 헬퍼 `_recent_atr_drop_multiple(prices, atr_period=9, lookback=2)`
  - `_SCREEN_DF_COLUMNS` 에 `recent_atr_drop_mult` 컬럼 추가, `screen_build_screening_df` 에서 계산
  - `_default_config` 에 `max_atr_drop_multiple: 2.5`, `screen_apply_filters` 7번째 단계 + `after_atr_drop` 통계
- `ui.py`:
  - `calc_wilder_atr` core 에서 import (차트 ATR 계산도 동일 함수 공유)
  - 사이드바 필터 expander 에 체크박스 + 슬라이더, `filter_config["max_atr_drop_multiple"]` 추가
  - 파이프라인 배지에 "급락 N", 필터 요약에 "급락 < ATR×2.5" 배지

### 적용 범위
- 미국·한국 양 자산군 동일 (spec 분기 불필요 — RS 정합성 검사와 같은 위치)

---

## UI 개편 — 한 화면 통합 + 독립 새로고침 ✅ (2026-05-15)

- **미국 + 한국을 한 화면에**: 자산군 사이드바 탭(`st.pills`) 제거.
  `render_screening_page()` 가 위=미국 / 아래=한국 으로 두 섹션을 세로 배치.
  사이드바엔 미국·한국 설정이 위아래로 함께 나열.
- **새로고침 독립 실행**: `_render_refresh_section` + `_refresh_worker`(백그라운드 스레드)
  + `_render_refresh_progress`(`@st.fragment(run_every=2)` 폴링).
  미국이 도는 동안 한국 버튼을 따로 눌러 동시 진행 가능. 진행바는 job dict 폴링으로 표시.
  - 스레드는 batch 함수(순수 파이썬)만 호출 — Streamlit API 미사용으로 ScriptRunContext 불필요.
  - `cache.py: _connect` 에 `PRAGMA busy_timeout=30000` — 두 스레드 동시 쓰기 락 경합 대비.
- **`init_cache()` 앱 시작 시 호출**: 캐시 DB 없는 새 환경에서도 읽기 경로 크래시 방지.

---

## 자동 갱신 — GitHub Actions ✅ (2026-05-15)

평일 장 종료 후 캐시 DB 자동 갱신 → 로컬 앱 시작 시 자동 동기화.

### 추가된 컴포넌트
- `scripts/refresh_cache.py` — 헤드리스 CLI (`--market us|kr`). batch 함수만 호출.
- `.github/workflows/refresh-us.yml` / `refresh-kr.yml` — 평일 cron + 텔레그램 알림
  - data-cache 브랜치에 orphan force-push 로 히스토리 1개만 유지 (~30MB binary)
  - 실패/예외 시 `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` Secrets 로 텔레그램 발송
- `screening/cache_sync.py` — `last_updated.txt` 비교 후 변경 시 DB 다운로드
  - 임시파일 → `os.replace()` 원자 교체, WAL/SHM 사이드카 정리
  - `requests` 우선, 없으면 `urllib` 폴백 — 외부 의존 추가 없음
  - 환경변수 `SCREENING_SKIP_REMOTE_SYNC=1` / `SCREENING_CACHE_REPO=owner/repo`
- `screening.py` 진입점에 `@st.cache_resource _sync_remote_cache_once()` — 프로세스당 1회만 호출
- `ui.py: _render_remote_sync_badge` — 사이드바 상단에 마지막 동기화 시각 + "지금 받기" 버튼

### 결정 사항
- **갱신 범위 = 지수 + 시세 + 메타** (메타는 TTL 7일 증분 — 평소엔 대부분 skip, 만료/신규만 외부 호출. 2026-05-20 정책 변경: Streamlit Cloud 에서 종목명/시총이 비어 뜨는 문제 해결을 위해 메타까지 포함하도록 확장)
- **DB 보관 = data-cache orphan 브랜치** (Release Asset 대비 권한·인증 단순)
- **알림 = 실패 시만 텔레그램** (성공은 조용)
- **일정 (cron)** — primary + 백업 2 (2026-05-19 다중화):
  - KR: `40 6 / 10 7 / 40 7 * * 1-5` UTC = 평일 KST **15:40 / 16:10 / 16:40**
  - US: `0 22 / 30 22 / 0 23 * * 0-4` UTC = 평일 KST **07:00 / 07:30 / 08:00**
  - `precheck` job 이 같은 날 `data-cache:last_updated.txt` 확인 후 이미 성공이면 스킵 (workflow_dispatch 는 항상 실행)
  - 동기: GitHub Actions 무료 플랜의 schedule 트리거가 부하 시간대에 누락/지연되는 알려진 한계 대응
    (실제 사례: 2026-05-19 KR 트리거 누락, 2026-05-18 KR 4시간 지연)

### 사용자 1회 세팅 (잔여)
- 레포 Settings → Secrets 에 `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` 입력
- Actions 탭에서 첫 워크플로우 수동 트리거 (또는 그냥 다음 평일 자동 실행 대기)
- 가이드: `docs/auto-refresh-setup.md`

---

## Phase 3: 매매일지와 통합 (사용자 담당)
- 사용자가 직접 `C:\테스트\`(매매일지) + `C:\스크리닝\` 을 상위 폴더로 묶음
- 하나의 Streamlit 앱에서 좌측 사이드바로 [매매일지] [스크리닝] 전환
- DB 파일은 분리 유지 권장 (`trading_journal.db`, `screening_cache.db`)

---

## 첫 화면 지수 110일 차트 ✅ (2026-06-11)

- 첫 화면의 나스닥/코스피 시장 요약 카드 아래에 카드 너비를 넘지 않는
  높이 190px 미니 캔들 차트 추가. 사이드바에서 지수를 바꾸면 S&P 500/코스닥도 동일 동작.
- `index_chart_snapshot` SQLite 테이블 추가:
  - 지수 갱신 때 기존 스냅샷과 신규 OHLC를 병합
  - 장 마감 후 갱신하므로 가장 늦은 날짜 봉도 포함
  - 최근 110개 완성 봉만 통째로 저장
- 앱 진입 시 원시 지수 데이터를 계산하지 않고 미리 계산된 스냅샷만 조회.
- 기존 `index_prices` Close 캐시는 유지해 RS 계산의 최신 날짜 동작에는 영향 없음.
- 원격 DB 병합 시 로컬의 오래된 지수 차트 행을 합치지 않아 110봉 제한 유지.

---

## 차트 교체 — Plotly → TradingView Lightweight Charts ✅ (2026-05-18)

차트 라이브러리를 Plotly Candlestick 서브플롯에서 TradingView 의
`streamlit-lightweight-charts-pro` 로 교체.

### 동기
- TradingView 스타일의 시각적 일관성 (캔들 두께, 십자선, 마지막 값 라벨)
- HTML5 canvas 기반으로 종목 전환 시 더 가볍게 다시 그려짐
- 기본 제공 인터랙션(crosshair, pan, zoom) 이 Plotly보다 직관적

### 변경 사항
- `requirements.txt`: `plotly>=5.18` 제거, `streamlit-lightweight-charts-pro>=0.3` 추가
- `screening/ui.py` `_render_chart` 전면 재작성:
  - `CandlestickSeries` (한국식 적/청)
  - `LineSeries` × 3: MA5(주황) / MA20(녹) / MA60(보라) — 모두 pane 0
  - `LineSeries` × 1: 9-day ATR Wilder (인디고) — pane 1
  - `ChartOptions(layout=LayoutOptions(pane_heights={0: factor=3, 1: factor=1}))`
    로 가격/ATR 패널 = 3:1 비율
  - Pretendard 폰트 우선 적용
  - 차트 위에 `{ticker} · 가격 (날짜)` 타이틀 (LWC 에 title 옵션 없음)
- `ui_load_chart_df(days)` 요구 데이터를 `lookback + 70` 으로 확장 (MA60 부트스트랩 분)
- 색상 상수: `_COLOR_MA` → `_COLOR_MA5`, `_COLOR_MA20`(#22c55e), `_COLOR_MA60`(#a855f7) 추가.
  `_COLOR_ATR_FILL` 제거(Plotly 전용)
- 차트 `key=f"lwc_chart_{spec['code']}_{ticker}"` — 티커 전환 시 재마운트 보장

### 검증
- 단위: 객체 그래프(5 시리즈, pane_ids=[0,0,0,0,1], 색상/높이/key) 일치 확인
- 통합: `_chart_preview.py` mini 페이지로 LWC iframe 마운트 + 11 canvas 렌더 +
  픽셀 샘플링으로 캔들 적/청 + MA5/20/60 + ATR 색상 모두 화면에 그려짐 확인

### 주의
- LWC 는 OHLC 유효성 검증(`open ≤ high`) — 실데이터는 항상 유효해서 문제 없음
- Streamlit DataFrame(glide canvas) 행 선택 → rerun → `_render_chart` 호출 흐름은
  Plotly 시절과 동일

---

## 컬럼명 일반화 ✅ (2026-05-18)

`dollar_volume` 컬럼명이 한국주식 맥락에서 의미 어색 (실제는 원화 거래대금) → `traded_value` 로 통일.

### 변경 범위
- `cache.py`: DDL `dollar_volume REAL` → `traded_value REAL`, INSERT/SELECT 쿼리, docstring
- `cache.py`: `_migrate_dollar_volume_column()` — 구 스키마 자동 RENAME COLUMN (SQLite 3.25+)
  - `init_cache()` 매 호출 시 PRAGMA 검사. 원격 동기화로 들어온 구 DB 도 처리.
- `core.py`: `_avg_dollar_volume` → `_avg_traded_value`, `avg_dollar_volume_20d` 컬럼,
  `min_dollar_volume` config 키
- `ui.py`: 필터 config 키, 랭킹 테이블 컬럼 참조, 차트 메트릭

### 호환성
- 신규 DB 는 새 컬럼명으로 즉시 생성
- 기존 로컬 DB / 원격 동기화로 들어온 구 DB 는 `init_cache()` 1회로 자동 변환
- GitHub Actions 워크플로우는 다음 실행 시 새 스키마 DB 생성 (코드 동일 패키지 사용)

---

## RS 가중 합산 컬럼 추가 ✅ (2026-05-19)

기존 단순 비율 RS와 Minervini 가중 RS를 나란히 표시. 테이블 위 `st.pills` 로 정렬 전환.

### 구현 내용
- `core.py`:
  - `_WEIGHTED_PERIODS = [(63,0.4),(126,0.2),(189,0.2),(252,0.2)]` 상수
  - `_calc_weighted_rs(close)` — `(C/C63)×0.4 + (C/C126)×0.2 + (C/C189)×0.2 + (C/C252)×0.2`
  - `screen_rank_rs()` — `days`를 `max(period+10, 263)`으로 확장, `rs_weighted` 컬럼 추가
  - `_RANK_DF_COLUMNS`에 `rs_weighted` 추가
- `ui.py`:
  - 테이블 위에 `st.pills` 로 "RS" / "RS가중" 정렬 선택
  - 활성 컬럼 헤더에 ▼ 표시 + bold 강조 (markdown 만 사용)
  - "RS가중" 셀 추가, 252일 부족 종목은 "—" 표시
  - 행 셀 버튼 key 를 **ticker 기반** 으로 변경 — 정렬 시 React reconciliation 오류 방지

### 동작 방식
- 기본 정렬: `rs` (단순 비율 20일)
- pills 로 RS / RS가중 선택 → 해당 컬럼 내림차순, 순위 재번호
- 252영업일 미만 종목은 `rs_weighted = NaN` → 정렬 시 맨 아래, 표시는 "—"
- top_n 컷은 `rs` 기준 유지 (screen_rank_rs), UI에서 재정렬만

### 시행착오 — 같은 함정 다시 밟지 말 것 ⚠️
구현 중 발생했던 오류와 해결책 — 비슷한 UI 작업 시 미리 체크할 항목:

1. **`NameError: name 'components' is not defined`** (theme.py)
   - 원인: `components.html(_NOTRANSLATE_JS, ...)` 사용하면서 `import streamlit.components.v1 as components` 누락
   - 교훈: `apply_theme()` 등에서 `components.html()` 호출 시 임포트 확인 필수

2. **Chrome 자동번역이 다시 동작 (MRAM → 엠람)**
   - 원인: `_NOTRANSLATE_JS` 가 `var p = window.document` 로 iframe 내부 문서만 건드림
   - 해결: `var p = window.parent.document` — `st.components.v1.html()` 은 iframe 안에서 실행되므로 부모를 잡아야 메인 페이지에 `translate=no` / `notranslate` 적용됨
   - 교훈: components.html 안의 JS 는 항상 `window.parent.document` 사용

3. **`NotFoundError: 'removeChild' 실패` (DOM reconciliation 오류)**
   - 원인: 행 셀 버튼 key 가 `f"...{row_pos}_{c_idx}"` 로 **위치 기반** → 정렬 변경 시 같은 key 에 다른 종목이 들어와 React 가 노드 식별 혼동
   - 해결: key 를 `f"...{ticker}_{c_idx}"` 로 **identity 기반** 변경 — React 가 행을 "이동" 으로 인식
   - 교훈: 재정렬 가능한 동적 리스트에서 element key 는 항상 데이터 identity 기반

4. **헤더 버튼 클릭 정렬 방식이 시각적으로 안 보임**
   - 원인: `div.st-key-scr_rank_header_*` 컨테이너의 헤더 버튼 텍스트가 Streamlit 기본 버튼 스타일과 충돌 → CSS specificity 문제로 텍스트 안 보임
   - 해결: 헤더 버튼 방식 폐기하고 테이블 위 `st.pills` 로 정렬 선택
   - 교훈: Streamlit nested 컨테이너 + 커스텀 CSS 는 specificity 가 까다로움. 명확한 위젯(`st.pills`, `st.radio`) 이 안전

5. **워크트리에만 변경 적용되고 메인 프로젝트에 반영 안 됨**
   - 원인: Claude Code 가 워크트리(`.claude/worktrees/...`) 에서 작업 중인데 사용자는 메인(`C:\스크리닝`) 에서 앱 실행
   - 해결: 변경을 양쪽에 모두 적용 또는 워크트리에서 작업 후 main 으로 merge
   - 교훈: 워크트리 작업 시작 시 사용자가 어디서 앱을 실행하는지 확인. 둘 다 commit 해야 함

---

## 로딩 속도 개선 + 차트 버그 수정 ✅ (2026-05-20)

### 1) 전 종목 일괄조회 (로딩 속도 ~6배)
- 문제: `screen_build_screening_df` / `screen_rank_rs` 가 종목별로 `cache_load_prices`+`cache_load_meta`
  를 개별 호출 → 커넥션 open/close + 쿼리 왕복이 수천 번. 실측 종목당 34ms → 나스닥 ~129초.
- 해결: `cache.py` 에 **일괄 로더 추가**
  - `cache_load_prices_bulk(tickers, days)` — TEMP 테이블 `_wanted` 에 대상 티커를 넣고
    JOIN + `ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY date DESC)` 로 종목별 최근 N행을
    쿼리 1회에 조회 후 pandas groupby 분리. (윈도우 함수를 전체 테이블이 아닌 대상 종목으로 한정)
  - `cache_load_meta_bulk(tickers)` — 메타 전체 1회 조회 후 대상만 dict 반환
- `core.py` 두 함수가 bulk dict 에서 읽도록 변경 (결과 동일성 검증: 단일 vs 일괄 0 불일치)
- 실측: KR 2515종목 build 85초→~15초, US 4219종목 129초→~22초. (결과는 `ui_load_ranked_df` ttl=300 캐시)

### 2) 0값 OHLC 행 보정 (캔들/ATR 폭주 수정)
- 문제: FDR 한국 데이터에서 거래 없는 날 등에 `Open/High/Low = 0` (Close만 유효) 행 발생.
  차트가 `high=max(OHLC)`, `low=min(OHLC)=0` 으로 잡아 **0에서 솟는 거대 캔들** + ATR True Range 폭주.
- 해결: `cache.py: _repair_ohlc()` — O/H/L 이 0/결측이면 같은 행 Close 로 채워 doji 처리.
  `cache_load_prices` + `cache_load_prices_bulk` 양쪽에 적용. Close만 쓰는 RS/거래대금엔 영향 없음.
  ATR-drop 필터(스크리닝)와 차트 ATR 패널 모두 정상화.

### 3) 차트 날짜축 버그 (00:00 표시) 수정
- 문제: `TimeScaleOptions.time_visible` 기본 **True** → 일봉인데 축/크로스헤어에 "00:00" 시각 표시.
  추가로 naive datetime 을 서버 로컬 타임존으로 해석 → 로컬(KST)/클라우드(UTC) 날짜 어긋남.
- 해결: `ui.py: _render_chart`
  - `ChartOptions(time_scale=TimeScaleOptions(time_visible=False, seconds_visible=False))`
  - `view_times = df_view.index.tz_localize("UTC")` 로 캔들/라인 time 을 UTC 자정 고정 →
    어느 환경에서나 동일 날짜로 표시 (검증: tz-aware UTC midnight → 정확한 epoch, config 에 timeVisible:false)

### 4) 차트 좌상단 이평선 범례
- `_render_chart` 타이틀 아래에 색칩 + 라벨 (● MA5 / ● MA20 / ● MA60) markdown 추가.

> ⚠️ 미검증: 1~4 모두 데이터/객체 레이어까지 검증. 브라우저 실제 렌더(범례 표시·축 날짜)는
> Streamlit 실행 환경이 필요해 코드 자동검증으로 대체 — 사용자 육안 확인 필요.

---

## 로딩 속도 개선 2탄 — 유니버스 캐싱 + 죽은 티커 정리 + ATR 최적화 ✅ (2026-05-21)

증상: 앱 첫 로드가 수분간 안 뜸. 원인 분석 결과 (서버 자체는 정상, 헬스 0.002s):
화면 첫 로드가 미국·한국 섹션 전체 스크리닝을 동기 블로킹하며, 그 안에서
**① FDR 티커목록 네트워크 호출(나스닥 7s+, 느린 날 수분~행)**, ② 200MB DB 읽기,
③ 3,800종목 파이썬 루프(~15s)가 누적. 콜드 디스크 + 느린 네트워크가 곱해져 "안 뜸".

### 1) 유니버스 DB 캐싱 (네트워크 구간 제거)
- `cache.py`: `universe(index_code, ticker, updated_at)` 테이블 신설 +
  `cache_save_universe()` / `cache_load_universe()`
- `ui.py`: `ui_load_index_tickers()` → DB 우선, 비었을 때만 FDR 폴백 후 저장.
  `ui_refresh_index_universe()` (갱신 경로 전용, 항상 FDR→저장) 추가.
- 갱신 경로(`refresh_cache.py` `_refresh_us/_refresh_kr`, `_start_refresh`)가
  FDR 최신 목록을 받아 universe 저장. → 화면 로드 시 티커목록 7.4s → **0.01s**.

### 2) 죽은 티커 자동 정리 (날짜 트리밍은 안 함)
- `cache.py`: `cache_prune_orphan_prices(vacuum=False)` — 현재 universe 에 없는
  티커의 시세 행 삭제. universe 비면 아무것도 안 지움(안전장치).
- 호출: 갱신 워커 끝(`vacuum=False`), `refresh_cache.py`(`vacuum=True`),
  `cache_sync._apply_remote` merge 후(`vacuum=False` — merge 가 죽은 티커 되살림 방지).
- 일회성 청소 스크립트 `scripts/prune_db_once.py` (universe 채우기+prune+VACUUM).
- ⚠️ **날짜 트리밍 안 함** (사용자 결정 — 장기 차트 위해 전체 기간 누적).
- 실측: 죽은 티커는 2,058행뿐 → DB 211MB→201MB (큰 효과 아님). 진짜 효과는 ①③.

### 3) ATR 계산 numpy 최적화
- `core.py` `calc_wilder_atr`: Wilder 평활 루프를 pandas `.iloc[]` → numpy 배열로.
  결과값 동일(검증: 5종목 ATR 최근15봉 비교 불일치 0). 나스닥 빌드 21.7s→15.7s.

### 검증
- 단위: ATR 신·구 동일, 임포트 OK, universe 4지수 적재(3868/503/811/1725).
- 통합: 실제 DB+코드로 streamlit 기동 → 미국·한국 양 섹션 랭킹+차트 정상 렌더,
  에러 없음. 파이프라인 워밍 기준 나스닥 32s→18s, 섹션합 최악 32s→18s + 5분 캐시.

### 잔여
- `screening_cache.db.prebackup` (211MB) — 정상 확인 후 사용자가 삭제하면 됨.

---

## 한국 관리종목 필터 (FDR KRX Dept 컬럼) ✅ (2026-06-15 재구현)

LS증권 API t1404/t1405가 관리종목 필터가 아닌 전체 종목 리스트를 반환함이 확인됨(2026-06-15 실증).
**FDR StockListing('KRX')의 `Dept` 컬럼**으로 대체. Streamlit Cloud에서도 동작 (KRX GitHub 캐시 경유).

### 규칙
- **제외(is_risk=True)**: `Dept`에 "관리종목" 포함 종목
- **참고 배지만 (제외 X)**: `Dept`에 "투자주의환기종목" 포함 종목
- 거래정지·정리매매: Volume=0 → 거래대금 300억 필터에서 자동 제거 → 별도 처리 불필요
- FDR 조회 실패 시 graceful degrade (플래그 미변경, 갱신 정상 완료)

### 변경 파일 (2026-06-15 재구현)
- `screening/kr_risk.py` — FDR `Dept` 컬럼 기반으로 전면 재작성 (LS API 코드 제거)
- `tests/test_kr_risk.py` — FDR mock 기반 테스트로 교체
- `screening.py` — LS secrets 로딩 코드 제거
- `.github/workflows/refresh-kr.yml` — LS env 주입 제거
- `.streamlit/secrets.toml.example` / `.env.example` — LS 키 항목 제거

### 사용자 세팅 불필요
- LS증권 API 키 불필요 — FDR 기반이므로 별도 설정 없음

---

## 미결정 (추후 확장 시 논의)
- [ ] 장중 실시간 조회 지원 여부 (현재는 장 마감 후 배치만)

---

## Google Drive 관심종목 자동 업데이트 ✅ (2026-06-15)

- 로컬 앱은 기존처럼 프로젝트 폴더의 나무증권 CSV를 직접 덮어쓴다.
- Streamlit Cloud는 사용자 PC 파일에 직접 접근할 수 없으므로 Google Apps Script 웹 앱을
  통해 사용자 Google Drive 폴더의 같은 이름 CSV를 덮어쓴다.
- Cloud 화면에는 Google Drive 업데이트 버튼과 기존 브라우저 다운로드 버튼을 함께 제공한다.
- 업로드 URL/토큰이 없거나 업로드가 실패해도 스크리닝과 수동 다운로드는 계속 동작한다.
- Google Drive 데스크톱 앱이 Drive 폴더를 PC로 동기화하면 HTS에서 해당 CSV를 가져올 수 있다.

### 변경 파일
- `screening/drive_upload.py` — Streamlit 비의존 Apps Script 업로드 클라이언트
- `screening/ui.py` — Cloud용 Google Drive 업데이트 버튼 및 다운로드 폴백
- `docs/google-drive-watchlist-uploader.gs` — Drive 파일 덮어쓰기 Apps Script
- `docs/google-drive-watchlist-setup.md` — 사용자 설정 가이드
- `.streamlit/secrets.toml.example` / `.env.example` — 업로드 URL·토큰 예시
- `tests/test_drive_upload.py` — 설정 검증 및 업로드 페이로드 테스트

---

## 섹터 RS 백엔드 1차 ✅ (2026-06-22)

주도섹터 안의 주도주를 보기 위한 백엔드 기반을 먼저 추가. UI는 추후 별도 작업.

### 설계
- 기존 필터와 RS 계산을 그대로 사용한다.
- 섹터 분석에는 `screen_rank_rs(..., top_n=None)` 로 전체 필터 통과 종목 랭킹을 넣는다.
- 섹터 점수는 `sector_score = 섹터 내부 상위 N개 종목 return_n 평균`으로 정의한다.
  - 같은 지수 기준에서는 `return_n` 정렬과 RS 정렬 방향이 동일하므로 기존 랭킹과 일관된다.
  - 한두 종목만 튀는 섹터와 섹터 전체 폭을 함께 보기 위해 `positive_ratio`, 평균/중앙 RS도 같이 제공한다.
- 섹터 메타가 없으면 `미분류`로 묶어 계산 흐름을 끊지 않는다.

### 변경 파일
- `screening/core.py`
  - `screen_rank_rs(top_n=None)` 전체 랭킹 반환 지원
  - `screen_build_sector_rankings()` 추가
  - 섹터 요약 컬럼: 종목 수, 양수 비율, 평균/중앙 수익률·RS, 섹터 점수, 1등 종목
  - 섹터 멤버 컬럼: 섹터 순위, 섹터 내부 순위, ticker/name/RS/시총/거래대금
- `screening/ui.py`
  - 향후 UI 연결용으로 기존 랭킹 결과에 `sector` 컬럼도 병합
- `screening/data_kr.py`
  - `data/kr_sector_map.csv` 기반 한국 섹터 매핑 로더 추가
  - `kr_save_sector_map()` 저장 헬퍼 추가
  - `kr_get_meta()`가 매핑된 sector를 metadata에 저장하도록 변경
- `data/kr_sector_map.csv`
  - 한국 업종 매핑용 CSV. 스키마: `ticker,name_kr,sector,source,updated_at`
  - `scripts/build_kr_sector_map.py --max-rows 500 --apply` 로 name-rule 기반 192개 초안 저장
- `scripts/build_kr_sector_map.py`
  - FDR KOSPI/KOSDAQ 목록을 읽어 종목명 키워드 기반 실전 섹터 후보 생성
  - 기본은 미리보기, `--apply` 지정 시 CSV 저장
- `tests/test_core_sector.py`
  - 섹터 점수 계산, 미분류 처리, 최소 섹터 크기 필터, 캐시 기반 전체 랭킹 연동 검증
- `tests/test_data_kr_sector.py`
  - 한국 섹터 CSV 매핑 및 `kr_get_meta()` 연동 검증
- `tests/test_build_kr_sector_map.py`
  - 이름 규칙 분류와 후보 생성 스크립트 검증

### 남은 결정
- name-rule 초안을 실제 사용하면서 잘못된 분류를 보정하거나, 추후 WICS/KRX 공식 분류로 교체할지 결정.
- UI에서 섹터 요약을 위에 둘지, 자산군별 랭킹 안에 필터/탭으로 넣을지는 추후 결정.

---

## 섹터 RS 백엔드 스냅샷/CLI ✅ (2026-06-23)

UI 작업 전에 로컬/서버 어디서든 섹터 강도를 직접 확인할 수 있는 백엔드 진입점을 추가.

### 구현
- `screening/sector.py`
  - `screen_build_sector_snapshot(index_code, period=20, top_n_per_sector=5, min_sector_size=1, ...)`
  - universe cache 로드, 비어 있으면 기존 지수별 종목 로더 fallback 후 cache 저장
  - 기존 파이프라인 재사용: screening DF -> 필터 -> index lag 정합성 -> `screen_rank_rs(top_n=None)` -> `screen_build_sector_rankings`
  - 기본 필터는 기존 UI 정책과 맞춰 미국/한국 분리
  - 한국 종목은 metadata DB의 sector가 비어 있어도 `data/kr_sector_map.csv` 값을 snapshot 단계에서 overlay
- `scripts/show_sector_rs.py`
  - 예: `py scripts/show_sector_rs.py --index-code KS11 --period 20`
  - `--top-sectors`, `--top-members`, `--min-sector-size`, `--max-tickers`, `--sector`, `--csv-dir` 지원
  - 특정 섹터만 확인할 때 `--sector 반도체` 처럼 실행
- `tests/test_sector_snapshot.py`
  - explicit tickers 경로, 한국 섹터 overlay, `max_tickers`, universe fallback/cache 저장 검증
- `tests/test_show_sector_rs.py`
  - CLI `--sector` 옵션이 요청 섹터 멤버만 출력하는지 검증

### 다음 단계
- Streamlit UI에 섹터 요약/섹터 내부 주도주 표시 방식 연결.
- 한국 `data/kr_sector_map.csv` name-rule 초안의 오분류를 실제 사용하면서 보정.

---

## LS 업종 API 기반 한국 섹터 보강 ✅ (2026-06-23)

한국 미분류 종목을 줄이기 위해 LS증권 업종 API를 섹터 매핑 생성 경로에 연결.

### 확인
- LS 공식 API 가이드의 업종 시세 경로 `/indtp/market-data` 사용.
- `t8424` 전체업종: `upcode`, `hname` 응답 확인.
- `t1516` 업종별종목시세: `upcode` 입력으로 구성 종목 응답 확인.
- `t1516`은 한 번에 40개 수준이며 `t1516OutBlock.shcode`를 다음 요청에 넣는 방식으로 이어받음.

### 구현
- `screening/ls_sector.py`
  - `.env`의 `LS_APP_KEY` / `LS_APP_SECRET` 로 OAuth 토큰 발급
  - `ls_fetch_industries()`, `ls_fetch_industry_members()`, `ls_build_sector_map()` 추가
  - 넓은 지수/대형주/제조업 버킷은 기본 제외, 필요 시 옵션으로 포함 가능
- `scripts/build_kr_sector_map_ls.py`
  - LS 업종 매핑 후보 생성 및 기존 `data/kr_sector_map.csv`와 병합
  - 기본 병합은 기존 수동/name-rule 행을 보존하고 빠진 종목만 추가
  - `--overwrite`, `--include-krx-theme`, `--include-broad`, `--max-industries` 지원
- `data/kr_sector_map.csv`
  - `scripts/build_kr_sector_map_ls.py --apply` 실행으로 총 2,626개 행 저장
  - source 분포: `ls-industry` 2,434개, `name-rule` 192개

### 검증
- `py scripts\build_kr_sector_map_ls.py --max-industries 1 --preview 5` 성공
- `py scripts\show_sector_rs.py --index-code KS11 --period 20 --top-sectors 8 --top-members 3`
  - 필터 통과 124개 중 미분류 2개 확인

---

## 섹터 RS Streamlit UI 1차 ✅ (2026-06-23)

백엔드/CLI로 확인하던 주도섹터와 섹터 내부 주도주를 Streamlit 화면에 연결.

### 구현
- `screening/ui.py`
  - `ui_load_sector_snapshot()` 캐시 함수 추가
  - 각 미국/한국 RS 랭킹 테이블 위에 `섹터 분석 · 주도섹터와 섹터 내부 주도주` expander 추가
  - `섹터 분석 계산` 체크박스를 켠 경우에만 전체 필터 통과 종목으로 섹터 스냅샷 계산
  - 섹터 요약 테이블: 순위, 섹터, 섹터점수, 양수비율, 종목수, 1등 종목, RS가중
  - 섹터 선택 박스로 해당 섹터 내부 주도주 표 표시
  - 데이터 새로고침 후 섹터 스냅샷 캐시도 함께 clear
- `tests/test_ui_sector_panel.py`
  - 섹터 요약/멤버 화면 표시 포맷 검증

### 사용
- 앱에서 미국주식 또는 한국주식 RS Top 표 바로 위 expander를 연다.
- `섹터 분석 계산`을 체크한다.
- 위 표에서 주도섹터를 보고, 아래 선택 박스에서 섹터 내부 주도주를 확인한다.

---

## 한국 위험종목 필터 LS 재구현 (FDR Dept → LS t1404/t1405) ✅ (2026-06-24)

2026-06-15에 "LS t1404/t1405가 전체 종목 리스트를 반환한다"며 FDR `Dept` 컬럼으로 갈아탔으나,
이는 **`jongchk` 카테고리 파라미터 누락**(시장구분 `gubun`과 혼동)으로 인한 호출 버그였음.
programgarden finance 패키지(최신 v1.6.11) 블록 정의로 정확한 스펙을 확인하고,
`.env` 키로 라이브 호출해 카테고리별 정상 동작을 재확인 → LS로 복귀.

### 확인 (2026-06-24 라이브)
- 경로 `/stock/market-data`, `t1404`(관리/불성실/투자유의), `t1405`(투자경고/매매정지/정리매매)
- `gubun=0`(전체) + `jongchk`로 카테고리 지정 시 **지정 종목만** 반환 (정리매매 5건, 단기과열 12건 등 카테고리별 상이 → 전체 리스트가 아님이 증명)
- 연속조회는 **응답 헤더 `tr_cont`="Y" + `tr_cont_key`** 로 이어받음. InBlock `cts_shcode`만으론 같은 페이지가 반복돼 누락 발생(관리종목 100→실제 106, 매매정지 100→실제 121).
- 라이브 결과: 총 225종목 (is_risk 149 / 배지 76)

### 분류 정책
- **제외(is_risk=True)**: 관리종목(t1404 j=1) · 매매정지(t1405 j=2) · 정리매매(t1405 j=3)
- **참고 배지(제외 X)**: 투자주의환기(t1404 j=4) · 투자경고(t1405 j=1) · 투자주의(t1405 j=4) · 단기과열(t1405 j=7)
- 한 종목이 여러 카테고리에 걸치면 labels 병합, is_risk는 OR

### 변경 파일
- `screening/kr_risk.py` — LS t1404/t1405 기반으로 전면 재작성. `ls_sector`의 OAuth 토큰/base url 재사용, 헤더 연속조회 페이지네이션, 카테고리 단위 실패 격리(graceful degrade)
- `tests/test_kr_risk.py` — FDR mock → LS mock(키 미설정/토큰 실패/분류·병합/카테고리 실패 격리) 4개로 교체
- `docs/ls-openapi-programgarden-reference.md` — t1404/t1405 위험종목 TR 스펙·주의사항 추가
- `CLAUDE.md` 필터 4번 — LS 기준으로 갱신
- 인터페이스(`kr_fetch_risk_flags() -> {code6: {is_risk, labels}}`) 불변 → `batch_kr.screen_refresh_risk_kr` 등 호출부 수정 0줄

### 검증
- 유닛 4개 + 전체 52개 테스트 통과, `py_compile` OK
- 실 API 라이브 통합 검증 완료 (위 수치)

### 배포 잔여 (사용자 몫)
- 로컬은 `.env` 키로 즉시 작동. **Streamlit Cloud**(secrets)와 **GitHub Actions**(refresh-kr) 환경에도
  `LS_APP_KEY`/`LS_APP_SECRET`를 넣어야 그쪽에서도 위험종목이 걸러짐 (미설정 시 필터만 조용히 skip).

### 참고 (programgarden 자료 운영 방침)
- LS TR 참고용 `C:\주식\programgarden` 레포는 **AGPL-3.0** → 스크리닝 레포로 복사·벤더링하지 않고
  상위 폴더에 두고 참고만 한다. 런타임 의존 없음(우리 코드는 clean-room 재구현).
- 최신화: `git -C "C:\주식\programgarden" fetch upstream && git -C "C:\주식\programgarden" merge --ff-only upstream/main

---

## 섹터-우선 스크리닝 화면 (메인 승격) ✅ (2026-06-24, 한국 우선)

기존 곁다리 섹터 expander를 **메인 화면**으로 승격. RS 평면 Top-N 대신 "주도 섹터 안의 주도주"를 본다.
설계/목업 합의: `.claude/plans/temporal-crafting-abelson.md`(승인됨), 확정 비주얼은 v2 목업.

### 동작
- 자산군 섹션 상단 토글: **`섹터별 보기`(기본) ↔ `전체 RS 보기`**(기존 화면 그대로)
- 섹터별 보기 = 히트맵 리본 + 지표카드(상승섹터/평균RS/최강섹터) + 강도순 섹터 아코디언
  - 섹터 정렬 = `sector_score`(상위 5종목 수익률 평균, 랭킹 안정용 5 고정)
  - 카드 펼침 → 그 섹터 RS Top N(전역 컨트롤 기본 20, 5~50) → 종목 클릭 시 기존 5MA·9ATR 차트(픽 로직 재사용)
- 백엔드 무변경: `screen_build_sector_snapshot`/`screen_build_sector_rankings`/`screen_select_sector_members` 재사용
  (멤버는 전부 보관, sector_score는 별도 계산 → 디스플레이 N과 정렬 N 분리)

### 변경 파일
- `screening/ui.py` — `_render_sector_view`, `_render_sector_member_rows`, `_toggle_sector`,
  HTML 빌더(`_build_sector_ribbon_html`/`_build_sector_metrics_html`/`_build_sector_card_html`),
  색조 `_sector_tint`/`_hex_blend`. 기존 `_render_sector_panel`(opt-in expander) 대체. `_render_screening_section`에 뷰 토글.
- `screening/theme.py` — `_SECTOR_CSS`(리본/카드/배지/바) + apply_theme 주입
- `tests/test_ui_sector_panel.py` — tint/blend/지표카드/카드/리본 테스트 +5

### 검증
- 전체 테스트 57개 통과, py_compile OK
- AppTest 헤드리스 스모크: 섹터 뷰 렌더(닫힘) → 토글 펼침(멤버 행) → 멤버 클릭→차트 경로 모두 예외 0
- 시각 확인(브라우저)은 사용자 육안 권장: `streamlit run screening.py`

### 미국/후속
- render는 미국/한국 공통이라 미국도 자동 적용(GICS 11섹터, 거칠어도 동작). 미국 industry 세분화/LS 이관은 별도 스펙.
- 별도 스펙: "US 데이터 yfinance→LS 이관 타당성 검토", 섹터 스냅샷 배치 프리컴퓨트(성능)

### 2차 개편 — 그리드 + 합산 + 느슨 필터 ✅ (2026-06-24, 사용자 피드백 반영)
스탁이지 "오늘의 업종" 참고. 아코디언 → **그리드 타일**로 전환.
- **타일 클릭으로 펼침**(별도 "RS Top N 보기" 버튼 제거, 공간 절약): 타일 = `st.button`(per-key CSS 색조),
  클릭하면 그 줄 아래로 종목 펼침. 한 번에 하나(`_select_sector`). `_build_sector_tiles_css`/`_render_sector_detail`.
- **섹터용 느슨 필터**: 거래대금 300억(코스피 770→124로 컷됨이 "반도체 4종목"의 원인)을 섹터 뷰에선
  기본 30억으로 낮추고 시총 0. 위험/정적제외는 유지. UI에 거래대금 슬라이더.
- **코스피+코스닥 합산**(사용자 결정 "합산+RS정확"): `screen_build_combined_sector_snapshot` 신설.
  `_build_index_ranked`로 시장별 ranked(각 시장 지수 대비 RS 정확) 산출 후 ranked/metadata 합쳐 섹터 재집계.
  → 반도체 4(코스피만)→21(코스피4+코스닥17), sector_score +26% rank5 주도섹터로 정상화.
  - 진단: kr_sector_map 분류는 정확. "4종목"은 코스피에 큰 반도체가 4개뿐(나머지는 코스닥)이었던 것.
- 검증: 전체 57개 테스트 통과(합산 머지/타일CSS 신규 포함), AppTest 합산 그리드 스모크(46섹터·반도체21·클릭→펼침→차트) 예외 0.

### 3차 — precompute & store (화면은 읽기만) ✅ (2026-06-24)
사용자 요청: "사이트는 보여주기만, 무거운 계산은 새로고침 때 다 저장". 기존 `index_chart_snapshot`/
`screening_metrics` precompute 패턴과 동일하게 섹터 결과 자체를 저장.
- **새 테이블 `sector_snapshot`**(scope·period·summary_json·members_json·updated_at):
  `cache_save_sector_snapshot`/`cache_load_sector_snapshot`(cache.py). 로드 시 `dtype=False`로 티커 앞자리 0 보존.
- **굽기**: `sector.screen_rebuild_sector_snapshot(market)` — KR 합산 1개 + US 2개 scope 계산·저장.
  새로고침 경로 양쪽(`refresh_cache.py` `_refresh_us`/`_refresh_kr`, 로컬 `_refresh_worker`)에 추가 → **데이터 새로고침 = 섹터까지 저장 완료**.
- **화면**: `_render_sector_view`가 `ui_load_stored_sector_snapshot`로 읽기만(실측 로드 0.015s, 굽기 1.3s).
  계산 기준 완전 고정(RS 20일·거래대금 30억). 라이브 슬라이더 제거. 미저장 시 "지금 계산" 폴백.
- **표시**: 수익률 상위 12개 섹터(`전체 섹터 보기` 토글로 전체). 클릭 → 저장된 그 섹터 종목 즉시 펼침.
- 검증: 58개 테스트 통과(캐시 라운드트립+티커0보존 신규), AppTest 저장-읽기 스모크(상위12·반도체21·클릭→차트) 예외 0.

### 4차 — 멤버 필터/지표 폰트/지수차트 사라짐 ✅ (2026-06-24, 사용자 피드백)
- **멤버 필터 = 코스피 절대수익률 기준**: 기존 rs(각 시장 지수 대비)는 KQ11 지수가 -23%(2026-06-23 마지막 봉 이상치)로 망가져
  코스닥 종목 rs가 +23%p 부풀려져 필터 우회(티씨케이 -16%인데 rs +6.8%p로 통과). → **종목 절대 20일 수익률 ≥ KOSPI(KS11) 20일 -5%p**
  로 변경(`_index_period_return`/`_render_sector_detail`). 비금속: 원익QnC/티씨케이 제외, 3종목만.
- **섹터당 상위 10개**만 펼침(이전 전체).
- **타일/지표 폰트 확대·굵게·Pretendard**: 타일 섹터명 20px/800, 지표카드 값 28px/800. `전체 섹터 보기` 토글을 보기방식 라디오 옆으로 이동(세로 절약).
- **지수 미니차트 사라짐 해결**: lightweight-charts iframe이 섹터 타일 클릭(리런)으로 사라지던 문제 →
  **정적 SVG 캔들**(`_index_chart_svg`)로 교체. 항상 떠 있음(인터랙션은 빠짐). 과거 정적 SVG↔대화형 왕복 이력의 재정착.
- ⚠️ 데이터 이상치: 2026-06-23 지수 마지막 봉이 KS11 -10%/KQ11 -8%로 찍힘(깨진 봉 의심) → 새로고침 권장.
- 검증: 58개 테스트 통과, AppTest(지수SVG차트 + 타일클릭 후 차트 유지 True + 비금속 3종목) 예외 0.`
