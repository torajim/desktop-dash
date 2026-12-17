# Desktop Dash

서브 모니터에 전체 화면으로 띄워 두는 대시보드예요. 책상에서 한 번 흘끗 봐도 읽히도록 숫자를 크게 두고, 나머지는 조용하게 만들었어요.

- **시각:** 24시간제 시:분과 초, 날짜와 요일
- **날씨:** 한 번에 한 도시씩 보여줘요. 현재 기온, 날씨, 체감 온도, 오늘 최고/최저, 강수 확률과 앞으로 24시간의 시간대별 기온 그래프, 강수량(mm) 막대, 그리고 7일 주간 예보(요일별 날씨, 강수확률, 최저·최고 기온)가 나와요. 좌우로 스와이프(마우스로 끌기), 휠, 키보드 ←/→, 오른쪽 위 도시 이름, 양옆 화살표로 수원·분당·서울을 오가요. 마지막에 본 도시를 기억해요. 배경색은 그 도시의 지금 하늘(맑은 낮, 밤, 흐림, 비, 눈)을 따라가요.
- **마우스 커서:** 날씨 영역 위에서는 늘 보이고, 다른 곳에서는 3초 동안 움직이지 않으면 숨어요.
- **시세:** 삼성전자, SK하이닉스, 비트코인(원화). 오른 건 빨강, 내린 건 파랑이에요. 아래 선 그래프는 주식은 오늘 장중, 비트코인은 최근 24시간이고, 점선은 전일 종가예요.
- **뉴스 티커:** 화면 아래로 주요 뉴스가 흘러가요. 제목이 속보, 긴급, 1보 같은 말로 시작하면 노란 `속보` 표시를 달고 3시간 동안 맨 앞에 둬요.

데이터는 모두 API 키 없이 쓰는 무료 소스에서 가져와요.

| 항목 | 출처 | 기본 갱신 주기 |
| --- | --- | --- |
| 날씨 | [Open-Meteo](https://open-meteo.com/) | 10분 |
| 주식 | 네이버 증권(가격), Yahoo Finance(장중 선 그래프, 네이버 실패 시 가격) | 30초 |
| 비트코인 | 업비트 공개 시세 API | 10초 |
| 뉴스 | 연합뉴스 최신기사 RSS, Google 뉴스 한국 주요 뉴스 RSS | 3분 |

주식 시세는 공식 공개 API가 아니어서 서비스 쪽이 바뀌면 막힐 수 있어요. 한쪽이 실패하면 다른 쪽으로 넘어가고, 둘 다 실패하면 마지막으로 받은 값을 계속 보여주면서 그 칸 구석에 `n분 전 데이터`라고 표시해요.

## 웹으로 열기 (설치 없음)

**주소: https://desktop-dash.vercel.app**

서브 모니터에서 이 주소를 열고 `F11`을 누르거나 날씨 영역 밖을 더블클릭하면 전체 화면이 돼요. 다시 누르면 돌아와요.

데이터는 Vercel 서울 리전(icn1)의 함수가 가져오고, Vercel CDN이 갱신 주기만큼 답을 캐시해요. 그래서 화면을 여러 개 띄워도 데이터 출처에는 주기마다 한 번씩만 요청이 가요. 개인 정보나 API 키는 쓰지 않아요.

### 로그인할 때 자동으로 띄우기 (Windows, Edge)

방법 1, 앱으로 설치:

1. Edge에서 주소를 열고 `…` 메뉴 > **앱** > **이 사이트를 앱으로 설치**를 눌러요.
2. `edge://apps`에서 Desktop Dash의 `…` > **장치 로그인 시 자동 시작**을 켜요.
3. 창을 서브 모니터로 옮기고 더블클릭해서 전체 화면으로 써요. 창 위치는 다음에도 기억해요.

방법 2, 처음부터 전체 화면으로 여는 바로가기 (PowerShell에서 한 번 실행):

```powershell
$edge = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
$lnk  = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\Desktop Dash.lnk"
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
$s.TargetPath = $edge
$s.Arguments  = "--app=https://desktop-dash.vercel.app --start-fullscreen --window-position=1920,0 --user-data-dir=`"$env:LOCALAPPDATA\desktop-dash\edge`""
$s.Save()
```

`--window-position`의 `1920,0`은 주 모니터 오른쪽에 서브 모니터가 있을 때 값이에요. 서브 모니터가 왼쪽에 있으면 `-1920,0`처럼 바꿔요. 지우려면 `shell:startup` 폴더에서 `Desktop Dash` 바로가기를 지우면 돼요.

### 직접 배포하기

이 레포를 Vercel 프로젝트에 연결하면 `main`에 푸시할 때마다 배포돼요. 설정은 `vercel.json`에 있어요(정적 파일은 `desktop_dash/web`, 함수는 `api/*.py`, 리전 `icn1`). Hobby(무료) 플랜으로 충분해요.

## 로컬 앱으로 설치 (선택, Windows)

인터넷 대신 PC 안에서 서버를 돌리고 싶을 때만 쓰면 돼요.

Python 3.10 이상이 필요해요. 없다면 PowerShell에서 `winget install Python.Python.3.12`로 설치할 수 있어요.

1. 레포를 받아요: `git clone https://github.com/torajim/desktop-dash`
2. 폴더에서 `setup.cmd`를 더블클릭해요.

`setup.cmd`가 하는 일:

1. `.venv`에 PyInstaller를 설치하고 테스트를 돌린 뒤 `dist\DesktopDash\DesktopDash.exe`를 만들어요.
2. 앱을 `%LOCALAPPDATA%\Programs\DesktopDash`에 복사해요.
3. 시작 메뉴에 `Desktop Dash`를 추가해요.
4. 시작프로그램 폴더에 `Desktop Dash` 바로가기를 넣어요. 로그인 후 15초 뒤에 서브 모니터에 전체 화면으로 열려요.
5. 바로 한 번 실행해요.

관리자 권한은 필요 없고, 사용자 프로필 밖은 건드리지 않아요.

Python 없이 설치하려면 GitHub Actions의 `build` 실행 결과에서 `DesktopDash-windows` 아티팩트를 받아요. 압축을 푼 폴더에 빌드된 앱(`dist\DesktopDash`)과 설치 스크립트(`scripts\`)가 같이 들어 있으니, 그 폴더에서 다음을 실행하면 돼요.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1
```

### 설치 옵션

```powershell
# 로그인 후 30초 기다렸다가 열기 (모니터가 늦게 잡히는 PC)
powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1 -Delay 30

# 시작프로그램에는 넣지 않고 설치만
powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1 -NoStartup
```

### 제거

```powershell
powershell -ExecutionPolicy Bypass -File scripts\uninstall_windows.ps1          # 앱과 바로가기
powershell -ExecutionPolicy Bypass -File scripts\uninstall_windows.ps1 -Purge   # 로그와 설정까지
```

## 쓰는 법

- **끄기:** 대시보드 창에서 `Alt+F4`. 창을 닫으면 앱도 같이 꺼져요.
- **전체 화면 풀기:** `F11`
- **다른 모니터에 띄우기:** 아래 설정에서 `monitor`를 바꿔요.

앱은 Edge(없으면 Chrome)를 주소창과 탭이 없는 앱 창으로 열고, 서브 모니터를 찾아 전체 화면으로 채워요. 모니터가 하나뿐이면 그 모니터에 띄워요. 데이터는 이 PC 안에서만 열리는 로컬 서버(`127.0.0.1:8765`)가 모아서 화면에 넘겨줘요.

## 설정

`config.example.json`을 `config.json`으로 복사해서 바꾸고 싶은 값만 남기면 돼요. 앱은 아래 순서로 찾아서 처음 찾은 파일을 써요.

1. 설치된 exe 옆: `%LOCALAPPDATA%\Programs\DesktopDash\config.json`
2. `%APPDATA%\desktop-dash\config.json`

| 키 | 기본값 | 설명 |
| --- | --- | --- |
| `monitor` | `"secondary"` | `"secondary"`, `"primary"`, 또는 모니터 번호(`0`, `1`, ...) |
| `browser` | `"auto"` | `"edge"`, `"chrome"`, 또는 브라우저 exe 전체 경로 |
| `port` | `8765` | 로컬 서버 포트 |
| `refresh` | 위 표 참고 | 항목별 갱신 주기(초) |
| `ticker_speed` | `90` | 뉴스 티커 속도(1080p 기준 초당 픽셀) |
| `pixel_shift` | `true` | 하루 종일 켜 둔 화면을 위해 5분마다 화면 전체를 몇 픽셀 옮겨요 |
| `cities` | 수원, 분당, 서울 | `{"name", "lat", "lon"}` 목록 |
| `stocks` | 삼성전자, SK하이닉스 | `{"name", "code"}` 목록(KRX 종목코드) |
| `crypto` | 비트코인 | `{"name", "market"}` 목록(업비트 마켓 코드, 예: `KRW-ETH`) |
| `news_feeds` | 연합뉴스, Google 뉴스 | `{"name", "url"}` RSS 목록 |

설정을 바꾼 뒤에는 앱을 껐다 켜야 반영돼요.

## 문제 해결

- **엉뚱한 모니터에 떠요:** `DesktopDash.exe --list-monitors`를 실행하면 `%LOCALAPPDATA%\desktop-dash\console.txt`에 모니터 번호가 적혀요. 원하는 번호를 `config.json`의 `monitor`에 넣어요.
- **어떤 칸에 데이터가 안 나와요:** `DesktopDash.exe --check`를 실행하면 같은 `console.txt`에 소스별 성공/실패가 적혀요. 소스 코드로 돌릴 때는 `python run_dash.py --check`가 바로 출력해요.
- **로그:** `%LOCALAPPDATA%\desktop-dash\desktop-dash.log`

## 개발

외부 패키지 없이 표준 라이브러리만 써요.

```bash
python run_dash.py --demo          # 가짜 데이터로 화면 확인 (네트워크 불필요)
python run_dash.py                 # 실제 데이터
python run_dash.py --server-only   # 서버만 띄우고 http://127.0.0.1:8765 를 직접 열기
python -m unittest discover -s tests -t .
```

```
desktop_dash/
  launcher.py      모니터 찾기, 브라우저 앱 창 띄우기, 명령줄 옵션
  server.py        로컬 HTTP 서버와 소스별 캐시 (실패 시 마지막 값 유지)
  sources/         weather, stocks, crypto, news 수집과 파싱
  web/             화면 (index.html, style.css, app.js)
scripts/           Windows 빌드, 설치, 제거
```
