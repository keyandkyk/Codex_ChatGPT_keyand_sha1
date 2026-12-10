# Python + Qt 테트리스 1.0

Python 3.10 이상과 PySide6(Qt 6)로 만든 싱글 플레이 **데스크톱 게임**입니다. 1.0에는 배경음악·효과음, 홀드, 고스트 블록, 다음 5개 미리보기와 T스핀·콤보·백투백 점수가 포함됩니다.

게임 소스, 새로 작성한 편곡·합성 음원·효과음과 오디오 생성 코드는 **GPL-3.0-only** 라이선스로 제공합니다. 배경음악의 바탕은 퍼블릭 도메인인 러시아 전통 민요 **코로베이니키(Korobeiniki, Коробейники)**의 선율입니다. 이 선율을 직접 전자음으로 편곡·합성했으며, 외부 음원 파일·MIDI·코드·샘플이나 기존 게임의 녹음은 복사하지 않았습니다. PySide6 등 외부 라이브러리에는 각 라이브러리의 라이선스가 적용됩니다.

## 버전과 실행 파일

현재 소스 버전과 창 제목은 **1.0**이며, 새 Windows 빌드의 내부 숫자 버전은 `1.0.0.0`입니다.

프로젝트 폴더는 **`코덱스 제작 테트리스 1.0`**입니다. 소스, 배경음악·효과음, 출처 안내, GPL 라이선스와 빌드 도구가 함께 들어 있습니다.

| 다운로드 | 대상 |
| --- | --- |
| [Tetris-1.0.exe](dist/Tetris-1.0.exe) | Windows 64비트 |
| [Tetris-1.0-Ubuntu-x86_64](dist/Tetris-1.0-Ubuntu-x86_64) | Ubuntu 22.04 이상, x86_64 |
| [qt_tetris-1.0-source.zip](dist/qt_tetris-1.0-source.zip) | 대응 소스, 오디오, 테스트, 빌드 도구와 라이선스 |
| [SHA256SUMS.txt](dist/SHA256SUMS.txt) | 배포 파일의 SHA-256 체크섬 |
| [BUILD_INFO.json](dist/BUILD_INFO.json) | 네이티브 빌드 환경과 검증 정보 |

실행 파일은 Python과 Qt를 포함하므로 Python을 별도로 설치할 필요가 없습니다. GUI를 표시할 운영체제 환경과 그래픽·오디오 시스템 라이브러리는 필요합니다. ARM 장치 및 다른 Linux 배포판은 이 배포본의 지원 대상이 아닙니다.

## 실행 파일로 시작

Windows에서는 `Tetris-1.0.exe`를 다운로드한 뒤 더블 클릭하세요. Ubuntu에서는 다운로드한 폴더에서 다음과 같이 실행합니다.

```sh
chmod +x Tetris-1.0-Ubuntu-x86_64
./Tetris-1.0-Ubuntu-x86_64
```

Ubuntu 데스크톱에 Qt의 X11 연동 라이브러리가 없다면 설치해야 합니다. 최소 서버·컨테이너 환경에는 데스크톱 세션도 별도로 필요합니다.

```sh
sudo apt-get install libxcb-cursor0 libxkbcommon-x11-0 libegl1 libopengl0 \
  libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0 libxcb-shape0 \
  libva-drm2 libva2 libva-x11-2 libdrm2 libxrandr2 libxext6
```

다운로드한 파일은 `SHA256SUMS.txt`와 비교할 수 있습니다. Ubuntu에서는 `sha256sum Tetris-1.0-Ubuntu-x86_64`, Windows PowerShell에서는 `Get-FileHash .\Tetris-1.0.exe -Algorithm SHA256`을 사용하세요.

## 소스로 실행

Windows에서는 프로젝트 폴더의 **`run.bat`을 더블 클릭**하세요. 프로젝트 안의 `.venv`를 사용하며, 없으면 자동으로 만들고 Qt를 설치합니다. 최초 설치에는 인터넷 연결이 필요합니다.

직접 실행하려면 저장소 루트에서 다음 명령을 사용하세요. 1.0 소스 ZIP을 풀었다면 압축 해제한 `qt_tetris-1.0` 폴더 안에서 가상환경을 만드는 단계부터 실행합니다.

Windows PowerShell:

```powershell
cd ".\코덱스 제작 테트리스 1.0"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Linux/macOS:

```sh
cd '코덱스 제작 테트리스 1.0'
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

GUI를 표시할 데스크톱 환경이 필요합니다. 웹 서버나 브라우저용 앱이 아니므로 HTTP 미리보기로 실행되지 않습니다. Codex Cloud에서는 Linux 데스크톱에서 실행할 수 있으며, 원격 뷰어의 소리 전달 여부와 별개로 **내 컴퓨터에서 실행하면 해당 기기의 오디오 장치로 음악과 효과음이 재생**됩니다.

## 메뉴와 조작

실행 직후 안내 메시지의 **확인**을 누른 뒤 상단 메뉴바의 **게임시작**을 클릭하세요. 시작 전에는 블록이 떨어지지 않습니다.

| 메뉴 / 키 | 동작 |
| --- | --- |
| 게임시작 / F2 | 점수와 보드를 초기화하고 시작 |
| 일시정지·계속하기 / P | 게임과 배경음악을 멈추거나 이어서 진행 |
| 게임중단 / F4 | 진행 중인 게임을 끝내고 결과 화면 유지 |
| 종료 / Ctrl+Q | 프로그램 종료 |
| 정보 | 버전, 음악 출처와 라이선스 안내 |
| ← / → | 좌우 이동 |
| ↓ | 소프트 드롭: 한 칸 빠르게 내리기 |
| ↑ / X | 시계 방향 회전 |
| Z | 반시계 방향 회전 |
| Space | 하드 드롭: 바닥까지 즉시 떨어뜨려 고정 |
| C / Shift | 홀드: 현재 블록 보관 또는 교환 |
| M | 전체 음소거 전환 |

진행 중에는 게임시작 메뉴가 비활성화됩니다. 새로 시작하려면 게임중단을 먼저 누르세요. 사운드 메뉴에서는 배경음악과 효과음을 각각 켜고 끌 수 있습니다. 게임 진행 중 **정보**를 열면 게임과 음악이 자동으로 일시정지되고, 창을 닫으면 이어집니다. 이미 일시정지한 상태에서 열었다면 닫은 뒤에도 일시정지를 유지합니다.

## 사운드

- 배경음악: 전통 민요 **코로베이니키**를 새로 편곡한 전자음 버전입니다. 120 BPM, 16마디, 약 32초의 음악을 반복 재생합니다. 게임 진행 중에만 재생하고 일시정지·중단·게임 오버·종료 시 멈춥니다.
- 소프트 드롭: 실제로 한 칸 내려갔을 때 작고 짧은 효과음을 재생합니다. 자동 낙하와 이동이 막힌 입력에는 재생하지 않습니다.
- 하드 드롭: 더 강하고 낮은 착지 효과음을 재생합니다.
- 1·2·3·4줄 동시 제거: 제거한 줄 수에 따라 구별되는 효과음을 재생합니다.
- 홀드: 성공적으로 보관·교환했을 때 효과음을 재생합니다.

음원은 `assets/audio/`의 PCM WAV 파일이며, `tools/generate_audio.py`로 다시 생성할 수 있습니다. 전통 선율은 퍼블릭 도메인이지만, 이 프로젝트의 새 편곡·합성 음원과 생성 코드는 GPL-3.0-only로 제공합니다. 자세한 출처와 라이선스는 **정보** 메뉴 또는 `assets/audio/CREDITS.txt`에서 확인할 수 있습니다. 오디오 장치가 없거나 재생을 지원하지 않는 환경에서도 게임 규칙과 화면은 동작합니다.

## 1.0 규칙

공식 테트리스 제품의 최신 규격 전체에 대한 인증을 주장하지 않습니다. 현대적인 싱글 플레이에 널리 사용되는 규칙을 다음과 같이 선택해 구현했습니다.

- 보이는 보드는 가로 10칸, 세로 20칸이며 위쪽에 숨김 영역 2줄이 있습니다.
- I, J, L, O, S, T, Z의 7종을 한 번씩 섞어서 공급하는 **7-bag**을 사용합니다. 다음 블록 5개를 보여 줍니다.
- 회전은 **SRS**와 벽·바닥 보정을 사용합니다. 고스트 블록은 현재 위치에서 하드 드롭할 착지 위치를 표시합니다.
- **홀드**는 현재 블록이 고정되기 전까지 한 번만 사용할 수 있습니다. 교환한 블록은 초기 회전과 생성 위치로 돌아옵니다.
- 바닥에 닿으면 **500ms의 고정 유예 시간**이 있습니다. 접지 상태의 성공한 이동·회전으로 유예 시간을 초기화할 수 있으며, 블록 하나당 최대 **15회**입니다. 소프트 드롭은 즉시 고정시키지 않고, 하드 드롭은 즉시 고정합니다.
- **T스핀**은 마지막 성공 동작이 회전이고 T 중심 주위의 대각선 4칸 중 3칸 이상이 막혀 있을 때 판정합니다. T가 향하는 쪽 두 모서리와 SRS 보정 단계에 따라 일반 T스핀과 미니를 구분합니다. 마지막 SRS 보정 테스트로 성공한 회전은 일반 T스핀으로 취급합니다. 실제 이동이 일어나면 회전 기록이 해제됩니다.
- 가득 찬 줄은 동시에 제거됩니다. 줄 제거 후 숨김 영역에 블록이 남거나 새 블록의 생성 공간이 막히면 게임 오버입니다.
- 10줄마다 레벨이 1 올라갑니다. 자동 낙하 간격은 700ms에서 레벨마다 60ms씩 줄어들며 최소 100ms입니다.

## 점수

아래 기본 점수에 **해당 블록을 고정하기 전 레벨**을 곱합니다.

| 동작 | 기본 점수 |
| --- | ---: |
| 1줄 / 2줄 / 3줄 / 4줄 제거 | 100 / 300 / 500 / 800 |
| T스핀, 제거 없음 / 1줄 / 2줄 / 3줄 | 400 / 800 / 1,200 / 1,600 |
| T스핀 미니, 제거 없음 / 1줄 / 2줄 | 100 / 200 / 400 |

- **백투백(B2B):** 4줄 제거 또는 줄을 제거한 T스핀·미니가 이어지면 두 번째부터 기본 점수가 1.5배입니다. 줄을 지우지 않은 블록은 연속 상태를 유지하고, 일반 1~3줄 제거는 연속 상태를 끊습니다.
- **콤보:** 연속으로 줄을 지우면 두 번째 제거부터 `50 × 콤보 수 × 레벨`을 추가합니다. 두 번째 연속 제거가 콤보 1입니다. 줄을 지우지 않으면 콤보가 끊깁니다.
- **소프트 드롭:** 실제로 내린 한 칸당 1점입니다.
- **하드 드롭:** 실제로 내린 한 칸당 2점입니다. 자동 낙하는 점수를 주지 않습니다.

퍼펙트 클리어 보너스나 멀티 플레이 공격 규칙은 없습니다.

## 파일과 검증

| 파일 | 역할 |
| --- | --- |
| `main.py` | Qt 화면, 메뉴, 입력과 경과 시간 처리 |
| `runtime_check.py` | 소스·실행 파일 공통 자동 스모크 검증과 JSON 결과 |
| `tetris_engine.py` | Qt와 독립된 게임 규칙과 점수 |
| `sound_manager.py` | 음악·효과음 재생과 음소거 |
| `assets/audio/` | 새 편곡·합성 WAV, 음원 출처와 라이선스 안내 |
| `assets/audio/CREDITS.txt` | 정보 메뉴에서 표시하는 버전·음악 출처·라이선스 안내 |
| `tools/generate_audio.py` | 오디오 재생성 |
| `tools/package_source.py` | 라이선스와 오디오를 포함하는 소스 ZIP 생성 |
| `build_exe.py` / `build_linux.py` | Windows·Ubuntu 네이티브 단일 파일 빌드 |
| `build_support.py` | 공통 리소스·라이선스 수집 및 실행 파일 크기 검사 |
| `licenses/` | 외부 라이브러리 라이선스 원문과 출처 안내 |
| `tests/` | 게임 규칙, Qt 메뉴·입력, 오디오 검증 |
| `version.py` | 앱·EXE 공통 버전 |

프로젝트 폴더에서 테스트합니다.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Linux/macOS에서는 `.venv/bin/python -m unittest discover -s tests -v`를 사용합니다. Qt 통합 테스트는 실제 창이나 오디오 장치에 의존하지 않도록 구성합니다.

Qt 공식 설치 안내: <https://doc.qt.io/qtforpython-6/gettingstarted.html>

## Windows 1.0 EXE 빌드

**Windows x86_64와 Python 3.12 64비트**에서 프로젝트 폴더로 이동한 뒤 다음 명령을 실행하세요. Linux에서 이 스크립트로 Windows EXE를 교차 빌드할 수는 없습니다. 빌드 의존성은 `requirements-build.txt`에 버전을 고정했습니다.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe build_exe.py
```

결과물은 `dist/Tetris-1.0.exe`입니다. Python 런타임, Qt, 오디오 파일·출처 안내, 게임의 GPL 라이선스와 외부 라이브러리 안내를 한 EXE에 묶습니다. 콘솔 없이 게임 창만 표시됩니다. 빌드 스크립트는 x86_64 Python인지 확인하고 UPX를 사용하지 않으며, 결과가 GitHub 단일 파일 제한인 100 MiB 미만인지 확인합니다.

창 제목, 앱 버전, EXE 이름과 Windows 버전 리소스는 모두 `version.py`의 `APP_VERSION`을 사용합니다. 오디오 파일은 EXE 내부에 포함되며 실행할 때 원래 소스 폴더를 찾을 필요가 없습니다.

## Ubuntu 1.0 실행 파일 빌드

**Ubuntu 22.04 x86_64와 Python 3.12**에서 프로젝트 폴더로 이동해 빌드하세요. Ubuntu 22.04 이상의 런타임 기준을 유지하기 위해 빌드 스크립트는 Ubuntu 22.04에서만 실행합니다. 더 최신 Ubuntu나 Debian에서 만든 실행 파일을 같은 호환성으로 표시하지 않습니다.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-build.txt
.venv/bin/python build_linux.py
```

결과물은 `dist/Tetris-1.0-Ubuntu-x86_64`입니다. Python, Qt, 오디오와 출처·라이선스를 포함하는 ELF 단일 실행 파일이며 실행 권한이 설정됩니다. Windows 빌드와 마찬가지로 UPX를 사용하지 않고 100 MiB 미만 크기를 확인합니다.

## 실행 파일 검증과 배포 라이선스

게임 실행 파일에 `--smoke-test 결과파일.json`을 전달하면 자동 검증 후 JSON 결과와 종료 코드 0(성공) 또는 1(실패)를 반환합니다. 검증에는 게임 동작과 번들 리소스 확인이 포함됩니다. 이 검증만으로 사용자의 실제 스피커 출력을 확인하는 것은 아닙니다.

```sh
QT_QPA_PLATFORM=offscreen ./dist/Tetris-1.0-Ubuntu-x86_64 --smoke-test smoke-linux.json
```

Windows에서는 창 없는 실행 파일의 종료를 기다리도록 PowerShell의 `Start-Process`를 사용합니다.

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
Start-Process -FilePath '.\dist\Tetris-1.0.exe' -ArgumentList '--smoke-test smoke-windows.json' -Wait
Get-Content .\smoke-windows.json
```

네이티브 Windows·Ubuntu 빌드와 검증은 저장소의 GitHub Actions 워크플로로도 수행합니다. 배포 폴더에는 두 실행 파일, 대응 소스 ZIP, `SHA256SUMS.txt`, `BUILD_INFO.json`과 플랫폼별 라이선스 안내가 함께 들어갑니다.

게임과 새 편곡·합성 음원은 GPL-3.0-only입니다. Python, Qt/PySide6/Shiboken, FFmpeg와 PyInstaller 등 외부 구성 요소에는 각 라이선스와 예외 조항이 적용되며, 모든 라이브러리를 게임의 GPL로 바꿔 표시하지 않습니다. 빌드 스크립트는 실제 설치 버전의 메타데이터와 라이선스 파일, Python 라이선스 및 `licenses/`의 원문·출처 안내를 실행 파일 내부와 다음 디렉터리에 함께 제공합니다.

- Windows: `dist/THIRD_PARTY_LICENSES/windows-x86_64/`
- Ubuntu: `dist/THIRD_PARTY_LICENSES/ubuntu-x86_64/`

실행 파일을 재배포할 때에는 같은 버전의 대응 소스와 이 라이선스 안내를 함께 제공하고, 각 구성 요소에 적용되는 배포 조건을 지켜야 합니다. Qt 등 원래 구성 요소의 소스와 라이선스 출처는 포함된 안내를 참조하세요.

## 1.0 소스 ZIP 만들기

Python 표준 라이브러리만으로 패키징할 수 있습니다.

```sh
python tools/package_source.py
```

결과는 `dist/qt_tetris-1.0-source.zip`입니다. 코드, 문서, 테스트, 오디오·출처 안내와 GPL 라이선스를 포함하며 `.venv`, 빌드 캐시, 이전 0.99 실행 파일·ZIP은 제외합니다. 동일한 소스 파일로 다시 만들면 같은 ZIP이 생성됩니다. 음원을 수정했다면 `python tools/generate_audio.py`로 WAV를 다시 만든 다음 패키징하세요.
