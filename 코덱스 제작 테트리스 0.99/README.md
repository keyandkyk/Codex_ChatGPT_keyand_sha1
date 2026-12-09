# Python + Qt 테트리스 0.99

Python 3.10 이상과 PySide6(Qt 6)로 만든 기본 싱글 플레이 테트리스입니다.

## 실행

**Windows 64비트 EXE:** [Tetris-0.99.exe](dist/Tetris-0.99.exe)를 다운로드한 뒤 더블 클릭하면 실행됩니다. Python과 Qt를 포함한 단일 실행 파일이므로, 실행할 PC에 Python이나 Qt를 별도로 설치할 필요가 없습니다. EXE만 다른 폴더로 복사해도 됩니다.

창 제목과 Windows 파일 속성의 제품/파일 버전은 **0.99**입니다. Windows 내부 숫자 버전은 `0.99.0.0`입니다.

소스 코드로 실행할 때는 아래 방법을 사용하세요. 명령 예시는 저장소 루트에서 시작합니다. 소스 ZIP을 풀었다면 압축 해제한 프로젝트 폴더에서 실행하세요.

Windows에서는 **`run.bat`을 더블 클릭**하세요. 프로젝트 안의 `.venv`를 사용하며, 없으면 자동으로 만들고 Qt를 설치합니다. 최초 설치에는 인터넷 연결이 필요합니다.

직접 실행하려면 PowerShell에서 다음 명령을 사용하세요.

```powershell
cd ".\코덱스 제작 테트리스 0.99"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

다른 운영체제에서도 같은 소스를 실행할 수 있습니다. 가상환경을 만든 뒤 해당 환경의 Python으로 `pip install -r requirements.txt`와 `python main.py`를 실행하세요.

## 메뉴와 조작

실행 직후 안내 메시지가 표시됩니다. **확인**을 누른 뒤 상단 메뉴바의 **게임시작**을 클릭하세요. 시작 전에는 블록이 떨어지지 않습니다.

| 메뉴 | 동작 | 단축키 |
| --- | --- | --- |
| 게임시작 | 점수와 보드를 초기화하고 시작 | F2 |
| 일시정지 / 계속하기 | 현재 게임을 멈추거나 이어서 진행 | P |
| 게임중단 | 진행 중인 게임을 끝내고 결과 화면 유지 | F4 |
| 종료 | 프로그램 종료 | Ctrl+Q |

진행 중에는 게임시작 메뉴가 비활성화됩니다. 새로 시작하려면 게임중단을 먼저 누르세요.

| 키 | 조작 |
| --- | --- |
| ← / → | 좌우 이동 |
| ↓ | 빠르게 한 칸 내리기 |
| ↑ / X | 시계 방향 회전 |
| Z | 반시계 방향 회전 |
| Space | 바닥까지 즉시 떨어뜨려 고정 |

## 규칙

- 보이는 보드는 가로 10칸, 세로 20칸입니다. 위쪽에는 생성과 회전을 위한 숨김 영역 2줄이 있습니다.
- I, J, L, O, S, T, Z의 7종 블록을 사용하며, 7종을 한 번씩 섞어서 순서대로 공급합니다.
- 블록은 자동으로 내려옵니다. 아래로 더 이동할 수 없는 상태에서 자동 낙하나 ↓ 입력이 발생하면 고정됩니다. Space는 즉시 고정합니다.
- 벽과 다른 블록을 통과할 수 없습니다. 회전은 표준 SRS 회전과 벽·바닥 보정을 적용합니다.
- 가득 찬 가로줄은 동시에 지워지고 위의 블록이 내려옵니다.
- **한 줄당 항상 100점**입니다. 2줄은 200점, 4줄은 400점이며 연속 제거, 동시 제거, 회전 기술, 낙하에 대한 추가 점수는 없습니다.
- 10줄마다 레벨이 1 증가합니다. 자동 낙하 간격은 700ms에서 레벨마다 60ms씩 줄어들며 최소 100ms입니다.
- 줄 제거 후 숨김 영역에 블록이 남거나 새 블록의 생성 공간이 막히면 게임 오버입니다.
- 다음 블록 1개를 보여줍니다. 홀드, 특수 블록, 효과, 사운드, 멀티 플레이는 없습니다.

## 파일과 검증

- `main.py`: Qt 화면, 메뉴, 키보드 입력과 낙하 타이머
- `tetris_engine.py`: Qt와 독립된 게임 규칙
- `tests/`: 게임 규칙과 Qt 메뉴·입력 검증

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Qt 공식 설치 안내: <https://doc.qt.io/qtforpython-6/gettingstarted.html>

## Windows EXE 다시 빌드하기

Windows 64비트 Python에서 다음 명령으로 같은 실행 파일을 만듭니다. 이번 빌드는 Python 3.14.0, PySide6 6.12.1, PyInstaller 6.22.3을 사용했습니다.

```powershell
cd ".\코덱스 제작 테트리스 0.99"
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe build_exe.py
```

결과물은 `dist/Tetris-0.99.exe`입니다. 다음 릴리스에서는 `version.py`의 `APP_VERSION`을 변경한 뒤 빌드하세요. 창 제목, 앱 버전, EXE 이름과 Windows 버전 리소스에 함께 반영됩니다.

빌드는 PyInstaller로 Python 바이트코드, Python 런타임과 Qt DLL을 한 EXE에 묶는 방식입니다. Python 소스를 C/C++ 기계어로 변환하는 방식은 아닙니다. 콘솔 창 없이 게임 창만 표시됩니다.
