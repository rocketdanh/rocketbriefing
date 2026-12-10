# 발사체 브리핑

발사체·우주 소식을 한곳에서 보는 웹앱입니다.

- 국내·해외 발사체 뉴스 (해외 기사는 한국어 번역과 원문 제목을 함께 표시)
- 한화에어로스페이스 기사 (우주 / 우주 외)
- 우주항공청·항우연 공지, 나라장터 공고, 학회 논문 마감과 행사 일정
- 국가 우주 로드맵 (우주항공청 공식발표·보도자료 기준)
- 같은 사건을 다룬 기사는 한 줄로 묶어서 표시

---

## GitHub에 올려서 웹앱으로 쓰기 (PC에서 약 10분)

### 1. 저장소 만들기
1. github.com에 로그인한 뒤 오른쪽 위 **+ → New repository**를 누릅니다.
2. Repository name에 `launch-briefing`을 입력합니다.
3. **Public**을 선택합니다. 무료 계정의 GitHub Pages는 Public 저장소에서만 쓸 수 있습니다.
4. **Create repository**를 누릅니다.

### 2. 파일 올리기
1. 받은 `launch-briefing.zip`의 압축을 풉니다.
2. 저장소 화면에서 **uploading an existing file**을 누릅니다.
3. 압축을 푼 `launch-briefing` 폴더 **안의 내용 전부**를 끌어다 놓습니다. `.github` 폴더도 포함해야 합니다.
4. 아래쪽 **Commit changes**를 누릅니다.

> `.github` 폴더가 보이지 않거나 올라가지 않았다면:
> **Add file → Create new file**을 누르고, 파일 이름 칸에 `.github/workflows/collect.yml`을 입력합니다.
> 그다음 `collect.yml` 내용을 그대로 붙여 넣고 **Commit changes**를 누릅니다.

### 3. 웹 주소 켜기
1. 저장소의 **Settings → Pages**로 들어갑니다.
2. Source를 **Deploy from a branch**로 두고, Branch는 **main**과 **/(root)**를 선택한 뒤 **Save**를 누릅니다.
3. 1~2분 뒤 같은 화면 위쪽에 주소가 나타납니다.
   예: `https://내아이디.github.io/launch-briefing/`

### 4. 자동 수집 켜기
1. **Settings → Actions → General**로 들어갑니다.
2. 맨 아래 Workflow permissions에서 **Read and write permissions**를 선택하고 **Save**를 누릅니다.
3. 저장소 위쪽 **Actions** 탭 → 왼쪽 **collect** → **Run workflow**를 눌러 한 번 실행합니다. 2~3분 걸립니다.

이후로는 매일 **06:47, 17:47(한국시간)**에 자동으로 수집되고, 같은 주소에 최신 소식이 반영됩니다.

### 5. 휴대폰 홈 화면에 추가
- **아이폰(Safari)**: 주소를 연 뒤 공유 버튼 → **홈 화면에 추가**
- **안드로이드(Chrome)**: 주소를 연 뒤 메뉴(⋮) → **홈 화면에 추가**

동료에게는 3단계의 주소만 보내면 됩니다. 로그인 없이 열립니다.

---

## Google Drive에 올리면 안 되나요?

Google Drive는 HTML 파일을 웹사이트로 열어 주는 기능이 없습니다. Drive에 올리면 파일로만 보이고 앱처럼 열리지 않습니다. 자동 수집도 되지 않으니 GitHub Pages를 쓰세요.

---

## 파일 구성

| 파일 | 역할 |
|---|---|
| `index.html` | 앱 화면 |
| `data.json` | 소식·일정·로드맵 데이터 (자동 갱신) |
| `data.seed.json` | 초기 데이터 백업 |
| `collect.py` | 수집 프로그램 |
| `.github/workflows/collect.yml` | 하루 2회 자동 수집 설정 |
| `.nojekyll` | GitHub Pages가 파일을 그대로 쓰도록 하는 설정 |
| `manifest.webmanifest`, `icon-*.png` | 홈 화면 아이콘 |

## 직접 관리하는 항목

`data.json`에서 학회(`conf`), 나라장터(`g2b`), 행사(`event`) 항목과 로드맵(`roadmap`)을 직접 추가하거나 고칠 수 있습니다. 직접 넣은 내용은 자동 수집 때 지워지지 않습니다.
GitHub에서 `data.json`을 연 뒤 연필 아이콘을 누르면 바로 수정할 수 있습니다.

## 자동 수집이 멈췄을 때

**Actions** 탭에서 실패한 실행(빨간 표시)을 열어 원인을 확인합니다.
두 달 넘게 저장소에 변경이 없으면 GitHub가 예약 실행을 멈출 수 있습니다. 이때는 Actions 탭에서 **Enable workflow**를 누르면 다시 켜집니다.
