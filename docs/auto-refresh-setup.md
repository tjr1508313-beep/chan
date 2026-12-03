# 자동 갱신 (GitHub Actions) 세팅 가이드

평일 장 종료 후 캐시 DB 가 GitHub Actions 에서 자동 갱신되어, 로컬에서 앱을
열면 즉시 최신 데이터로 시작되는 흐름.

## 동작 요약

```
GitHub Actions  (월~금)
   KR  15:40 KST  →  scripts/refresh_cache.py --market kr
   US  07:00 KST  →  scripts/refresh_cache.py --market us
        → 지수 OHLC 최근 110개 완성 봉 스냅샷도 미리 계산
        ↓
   data-cache 브랜치(orphan)에 manifest + 50MiB 분할 gzip + last_updated.txt 강제 푸시
        ↓
로컬 PC: 앱 시작 시 cache_sync 가 자동으로 data-cache 의 stamp 확인
   → 로컬 < 원격 이면 DB 다운로드 후 교체
   → 사이드바에 "자동 갱신: 최신 / 마지막: YYYY-MM-DD HH:MM KST" 배지
```

실패 시 텔레그램으로 알림 (성공은 조용).

2026-12-04부터 `screening_cache.manifest.json`과 `screening_cache.db.gz.part-*`를
게시한다. gzip 자체가 100MB를 넘는 경우를 막기 위해 최대 50MiB씩 분할하며,
각 파일의 크기와 SHA-256을 검증한 뒤 재조립한다. 앱과 Actions는 동일한
다운로더를 사용하고, 이전 단일 `.db.gz` 또는 `.db`도 읽을 수 있다.
전송 오류나 손상은 기존 DB를 보존하며 새 스냅샷 게시를 중단한다.

## 1회만 하면 되는 세팅

### 1. GitHub Secrets 등록

레포 `Settings → Secrets and variables → Actions → New repository secret`:

| 이름 | 값 |
|---|---|
| `TELEGRAM_BOT_TOKEN` | BotFather 에서 발급한 봇 토큰 (`123456:ABC...`) |
| `TELEGRAM_CHAT_ID` | 알림을 받을 채팅 ID (개인 채팅이면 본인 user_id, 그룹이면 `-` 시작 음수) |

> chat_id 모르겠으면 `@userinfobot` 에게 메시지 보내면 알려줌.

### 2. data-cache 브랜치 부트스트랩 (선택)

브랜치는 첫 워크플로우가 자동 생성한다. 다만 첫 실행은 캐시가 없어 처음부터 받느라
오래 걸린다 (US 15~25분, KR 4~6분). 기존 로컬 DB 가 있으면 미리 푸시해 시간 단축
가능:

```powershell
# 현재 로컬 캐시를 data-cache 브랜치 초기값으로 푸시
# (GitHub 100MB 파일 제한 회피 — 압축 후 최대 50MiB씩 분할)
git checkout --orphan data-cache
git rm -rf --cached .
python -m scripts.cache_archive pack --output .
"$(Get-Date -AsUTC -Format o)" | Out-File -Encoding utf8 last_updated.txt
"market=manual" | Add-Content -Encoding utf8 last_updated.txt
git add -f screening_cache.manifest.json screening_cache.db.gz.part-* last_updated.txt
git commit -m "initial cache snapshot"
git push --force origin data-cache
git checkout main
```

### 3. (옵션) 첫 실행 수동 트리거

레포 `Actions` 탭 → `Refresh US cache` / `Refresh KR cache` → `Run workflow` 로
즉시 한번 돌릴 수 있음. 시각이 맞을 때까지 기다리지 않아도 됨.

## 일정 (cron, UTC 기준)

| Workflow | cron | KST |
|---|---|---|
| `refresh-kr.yml` | `40 6 * * 1-5` | 평일 15:40 |
| `refresh-us.yml` | `0 22 * * 0-4` | 평일 07:00 (UTC 일~목 = KST 월~금) |

> ⚠️ GitHub Actions cron 은 정확한 시각 보장 X — 수 시간 지연되거나 하루 통째로
> 누락되는 경우가 있음. 아래 **외부 cron 트리거 세팅**을 권장.

---

## 외부 cron 트리거 (권장) — cron-job.org

GitHub Actions 스케줄러는 무료/공개 레포에서 수 시간 지연 또는 하루 누락이
빈번하다. `cron-job.org` (무료) 에서 GitHub API 를 직접 호출해 `workflow_dispatch`
로 트리거하면 훨씬 안정적.

워크플로에 이미 `workflow_dispatch` 가 설정돼 있으므로 **워크플로 파일 수정 불필요**.

### 1단계 — PAT 발급 (workflow 권한)

기존 `SCREENING_CACHE_TOKEN` 은 `Contents: read-only` 라 워크플로 트리거 불가.
**별도** PAT 를 새로 발급:

1. https://github.com/settings/personal-access-tokens/new 열기
2. **Token name**: `screening-trigger` (식별용)
3. **Expiration**: 1년
4. **Repository access**: `Only select repositories` → `tjr1508313-beep/chan`
5. **Repository permissions** → `Actions` 항목 → **`Read and write`**
   (이것만 설정, 나머지 `No access`)
6. `Generate token` → 토큰 즉시 복사 (`github_pat_...`)

### 2단계 — cron-job.org 가입 & 잡 등록

1. https://console.cron-job.org 에서 무료 가입 (이메일만 있으면 됨)
2. 상단 `CREATE CRONJOB` 클릭

#### KR 잡 설정

| 항목 | 값 |
|---|---|
| **Title** | `Refresh KR cache` |
| **URL** | `https://api.github.com/repos/tjr1508313-beep/chan/actions/workflows/refresh-kr.yml/dispatches` |
| **Execution schedule** | `Custom` → 아래 cron 표현식 직접 입력 |
| **cron 표현식** | `45 6 * * 1-5` (UTC 06:45, KST 15:45 — 월~금) |
| **Request method** | `POST` |
| **Request body** | `{"ref":"main"}` |

`Advanced` 탭 → `Request headers` 에 아래 두 항목 추가:

```
Authorization: Bearer github_pat_여기에_붙여넣기
Accept: application/vnd.github+json
Content-Type: application/json
```

`CREATE` 버튼으로 저장.

#### US 잡 설정 (필요 시)

| 항목 | 값 |
|---|---|
| **Title** | `Refresh US cache` |
| **URL** | `https://api.github.com/repos/tjr1508313-beep/chan/actions/workflows/refresh-us.yml/dispatches` |
| **cron 표현식** | `5 22 * * 0-4` (UTC 22:05, KST 07:05 — UTC 일~목) |
| **Request method / headers / body** | KR 잡과 동일 |

### 3단계 — 동작 확인

저장 직후 cron-job.org 대시보드에서 **`Run now`** 버튼 → GitHub Actions 탭에
`workflow_dispatch` 트리거 실행이 뜨면 정상.

> **기존 GitHub Actions cron 은 그대로 유지** — cron-job.org 가 실패해도
> GitHub 스케줄러가 백업으로 동작. 두 경로 중 하나가 성공하면 precheck 가
> 당일 중복 실행을 자동 스킵.

### PAT 만료 후

1년 뒤 GitHub 이메일 알림 → 같은 방법으로 재발급
→ cron-job.org 잡의 `Authorization` 헤더 값만 교체.

## 갱신 범위

- ✅ 지수 시세 (`^IXIC`, `^GSPC`, `KS11`, `KQ11`)
- ✅ 첫 화면 지수 차트 스냅샷 (`index_chart_snapshot`)
  - 기존 스냅샷과 신규 OHLC를 병합
  - 가장 늦은 날짜 봉 1개를 제외하고 최근 110개만 저장
  - 앱 화면은 이 스냅샷만 읽으므로 사이트 진입 시 차트 데이터 계산 없음
- ✅ 구성종목 시세 (NASDAQ + S&P500 / KOSPI + KOSDAQ)
- ✅ **메타데이터** (시총·이름·섹터·중국기업 여부) — TTL 7일 증분 갱신 (보통은 skip, 만료/신규만 외부 호출)

메타는 자주 변하지 않아 대부분의 실행에서는 실제 외부 API 호출 없이 스킵된다.

## 환경변수로 끄기 / 다른 레포 가리키기

```powershell
# 자동 동기화 끄기 (로컬에서 자체 DB 만 쓰고 싶을 때)
$env:SCREENING_SKIP_REMOTE_SYNC = "1"

# 다른 GitHub 레포의 캐시를 받게 변경
$env:SCREENING_CACHE_REPO = "owner/repo"
```

## Private 레포일 때 — PAT(Personal Access Token) 세팅

Private 레포의 raw URL 은 비인증 호출 불가 → 로컬 앱이 401/404 받음.
PAT 를 발급해 로컬에 저장하면 인증된 다운로드로 동작.

### 1) PAT 발급 (Fine-grained 권장, 5분)

1. https://github.com/settings/personal-access-tokens/new 열기
2. **Token name**: `screening-cache-readonly` 같은 식별 가능한 이름
3. **Expiration**: 1년 (만료 후 재발급 — 만료 알림 옴)
4. **Repository access**: `Only select repositories` → 본인 스크리닝 레포 (`tjr1508313-beep/chan`) 만 선택
5. **Repository permissions**: 아래로 스크롤 → **`Contents`** 항목을 **`Read-only`** 로
   - 다른 권한은 모두 `No access` 유지 — 토큰이 유출돼도 캐시 다운로드 외엔 못 함
6. `Generate token` → 표시된 토큰 (`github_pat_...`) 을 **즉시 복사** (다시 못 봄)

> Classic PAT 도 동작하지만 권한 범위가 넓어 권장하지 않음.

### 2) 로컬에 토큰 저장 (둘 중 하나)

**A. `.streamlit/secrets.toml` (권장)**

```toml
# C:\스크리닝\.streamlit\secrets.toml
github_cache_token = "github_pat_여기에_붙여넣기"
```

> 이 파일은 `.gitignore` 에 이미 등록 → 절대 git 에 안 올라감.

**B. 환경변수**

```powershell
# 영구 설정 (재부팅 후에도 유지)
setx SCREENING_CACHE_TOKEN "github_pat_여기에_붙여넣기"

# 임시 (현재 PowerShell 세션만)
$env:SCREENING_CACHE_TOKEN = "github_pat_여기에_붙여넣기"
```

A 와 B 둘 다 설정돼 있으면 **B(환경변수) 가 우선**.

### 3) 앱 재시작

기존 Streamlit 프로세스 종료(Ctrl+C) → `streamlit run screening.py` 다시 실행.
사이드바 상단에 "자동 갱신: 방금 동기화" 떠야 정상.

### 토큰 만료 후

만료 7일 전 GitHub 이메일 알림 → 같은 페이지에서 `Regenerate token` 으로 갱신
→ 로컬 토큰만 새 값으로 교체 (다른 변경 불필요).

### 토큰이 유출됐다고 의심되면

GitHub Settings → Personal access tokens → 해당 토큰 `Revoke` 1초.
권한이 `Contents: Read-only` 뿐이므로 다른 데이터엔 영향 0.

## LS증권 OpenAPI 키 (한국 관리종목 필터)

한국 관리종목·거래정지·정리매매 자동 제외를 위해 LS증권 REST OpenAPI 를 사용한다.

### 키 발급

1. LS증권 계좌 개설 후 OpenAPI 앱 등록 → **조회전용(주문권한 없음)** App Key/Secret 발급
   - 조회전용이라 유출돼도 시세 조회만 가능 (주문/이체 불가)

### 로컬 세팅

`.streamlit/secrets.toml`:

```toml
ls_app_key = "발급받은_APP_KEY"
ls_app_secret = "발급받은_APP_SECRET"
```

또는 환경변수 `LS_APP_KEY` / `LS_APP_SECRET`.

### GitHub Actions (클라우드 캐시도 관리종목 반영)

레포 `Settings → Secrets and variables → Actions` 에 추가:

- `LS_APP_KEY`
- `LS_APP_SECRET`

키 미설정 시 관리종목 플래그만 비고, 나머지 갱신은 정상 동작한다 (graceful degrade).

## 문제 진단

- **앱 사이드바에 "원격 캐시 없음"** → `data-cache` 브랜치가 아직 안 만들어짐.
  Actions 탭에서 수동 트리거 1회.
- **"동기화 실패"** → 네트워크 / 레포 비공개 시 raw URL 접근 불가. 레포 public
  으로 두거나, 토큰 인증 방식으로 변경 필요 (현재는 비인증 raw URL 사용).
- **텔레그램 알림이 안 옴** → Secrets 두 개가 모두 입력됐는지, 봇이 본인과의
  채팅 첫 메시지를 한 번 받았는지 확인.
- **DB 가 너무 크다는 푸시 에러** → 30MB 까지는 raw 다운로드 제한 안에 들어옴.
  100MB 넘어가면 git LFS 또는 Release Asset 방식으로 전환 필요.
