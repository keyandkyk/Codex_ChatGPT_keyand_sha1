# 함께 배포하는 구성요소의 라이선스와 출처

게임 코드와 새로 편곡·합성한 오디오는 프로젝트의 `LICENSE`에 따라 GPL-3.0-only로 제공합니다. Python, Qt, PySide6, Shiboken6, FFmpeg, PyInstaller와 그 구성요소에는 각각의 라이선스와 예외 조항이 적용됩니다. 이 폴더의 외부 라이선스와 저작권 고지는 게임의 저작권 고지로 대체하지 않습니다.

이 폴더에는 다음 공식 소스 버전에서 가져온 라이선스 전문과 저작권 고지를 원문 그대로 보관합니다. 각 파일의 정확한 다운로드 URL과 SHA-256은 `PROVENANCE.json`에 있습니다.

| 위치 | 출처와 범위 |
| --- | --- |
| `PySide6-6.12.1/LICENSES/` | PySide6·Shiboken6 공식 `pyside/pyside-setup`의 `v6.12.1` 라이선스 |
| `qt-6.12.1/qtbase/` | Qt Core·Gui·Widgets 등의 라이선스, 외부 구성요소 고지 및 연결된 라이선스 파일 |
| `qt-6.12.1/qtdeclarative/` | Qt QML·Quick 등의 라이선스와 외부 구성요소 고지 |
| `qt-6.12.1/qtmultimedia/` | Qt Multimedia 라이선스와 FFmpeg 등을 포함한 외부 구성요소 고지 |
| `FFmpeg-9.0.2/` | FFmpeg 9.0.2의 LGPL v2.1 전문과 라이선스 구성 설명 |
| `PyInstaller-6.22.3/COPYING.txt` | PyInstaller의 GPL 라이선스, 부트로더 배포 예외 및 구성요소 고지 |

Qt와 PySide6·Shiboken6는 LGPL/GPL 선택 라이선스를 포함합니다. 설치된 패키지의 `License-Expression`과 버전은 빌드 시 생성하는 패키지 메타데이터에도 남깁니다. Qt Multimedia가 제공하는 FFmpeg 바이너리는 LGPL v2.1-or-later 및 해당 소스의 허용적 라이선스 고지 대상입니다. Qt의 `qt_attribution.json`에는 각 구성요소의 저작권자, 라이선스, 버전과 사용 범위가 기록되어 있습니다.

Qt의 구성요소 고지는 플랫폼별로 빠뜨리지 않도록 소스의 런타임 관련 고지를 넓게 포함했습니다. **여기에 고지가 있다고 해서 해당 구성요소가 모든 실행 파일에 포함된다는 뜻은 아닙니다.** 실제 포함된 라이브러리와 정확한 설치 패키지 버전은 각 플랫폼의 빌드 결과와 메타데이터를 기준으로 확인하세요. Python 라이선스 전문도 사용한 Python 설치에서 빌드 시 복사합니다.

## 대응 소스와 재빌드

- PySide6·Shiboken6: <https://github.com/pyside/pyside-setup/tree/v6.12.1>
- Qt Base: <https://github.com/qt/qtbase/tree/v6.12.1>
- Qt Declarative: <https://github.com/qt/qtdeclarative/tree/v6.12.1>
- Qt Multimedia: <https://github.com/qt/qtmultimedia/tree/v6.12.1>
- FFmpeg: <https://github.com/FFmpeg/FFmpeg/tree/n9.0.2>
- PyInstaller: <https://github.com/pyinstaller/pyinstaller/tree/v6.22.3>

프로젝트 소스 ZIP과 빌드 스크립트로 실행 파일을 다시 만들 수 있습니다. 외부 라이브러리의 수정·교체 및 재배포에는 해당 라이브러리의 라이선스 조건을 적용하세요. 출처 링크와 이 고지 파일은 각 라이선스가 요구하는 대응 소스 제공 등의 의무를 대체하지 않습니다.
