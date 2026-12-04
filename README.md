# 원주 의료기관 지도

건강보험심사평가원(이하 심평원)이 공개한 병원정보로 만든 **원주시 의료기관 지도**입니다.
「생성형 AI 도구를 활용한 취창업 설계 프로젝트」(컴퓨터공학과 2025 김)의 결과물로, 지원 목표인 심평원이 직접 개방한 데이터를 다뤄 보는 것을 목적으로 했습니다.

## 기능

1. **데이터 표시** – 원주시 요양기관 515곳을 지도(마커 군집)와 목록으로 표시, 마커·목록을 누르면 주소·전화·진료과목·의사 수 팝업
2. **종별 필터** – 상급종합·종합병원·병원·요양병원·정신병원 / 의원 / 치과병원·치과의원 / 한방병원·한의원 / 보건소·보건지소·보건진료소
3. **진료과목 필터** – 의과·치과·한방 46개 과목(괄호 안은 해당 기관 수)
4. 기관명 검색, 필터 초기화, 휴대폰 화면(하단 시트) 지원

## 데이터

| 항목 | 내용 |
|---|---|
| 원자료 | 공공데이터포털 「건강보험심사평가원_전국 병의원 및 약국 현황_20260930」 (https://www.data.go.kr/data/15051059/fileData.do) |
| 사용 파일 | `1.병원정보서비스(2026.9.).csv`, `5.의료기관별상세정보서비스_03_진료과목정보(2026.9.).csv` |
| 추출 조건 | 시군구코드 `320400`(원주시) → 515곳, 진료과목 2,779건(495곳) |
| 기준일 | 2026. 9. 30. (파일 등록 2026-10-19) |
| 이용 조건 | 공공누리 제1유형(출처표시) – 화면 하단과 지도 귀퉁이에 출처 표시 |
| 결과 파일 | `data/wonju_hospitals.json`, `data/data.js`(같은 내용, `file://`로 열어도 동작) |
| 무결성 | `wonju_hospitals.json` SHA-256 = `075147792d75d1c1500d920b16466aa83838d1a5ba8f4c55a84af2891968f261` |

원자료 설명에 따르면 이 파일은 심평원 **병원정보서비스 Open API** 등의 데이터셋을 분기별로 추출한 것입니다. 기획서 원안은 Open API 직접 호출이었으나, 서비스키 없이도 같은 결과를 재현할 수 있도록 파일 방식을 기본으로 하고 API 방식은 `tools/collect.py api`로 남겨 두었습니다.

> 요양기관이 신고한 정보라 실제 운영 상태와 다를 수 있습니다. 방문 전 전화로 확인하세요.

## 실행

> **`index.html`을 더블클릭해 파일로 열면(file://) 배경 지도가 나오지 않습니다.** 브라우저가 출처(Referer) 헤더를 보내지 않아 OpenStreetMap이 타일을 `403 Access blocked`로 차단하기 때문입니다(https://wiki.openstreetmap.org/wiki/Blocked). 이 경우 화면에 실행 방법 안내가 뜨고, 마커·목록·필터는 그대로 동작합니다.

- **맥:** `start-mac.command` 더블클릭 → 브라우저가 http://127.0.0.1:8000 으로 열림
  (처음 한 번 "확인되지 않은 개발자" 경고가 나오면 Finder에서 우클릭 → 열기. 끝낼 때는 터미널 창을 닫기)
- **윈도우:** `start-windows.bat` 더블클릭 (Python 3 필요)
- **직접 실행:** 이 폴더에서 `python3 -m http.server 8000 --bind 127.0.0.1` 후 http://127.0.0.1:8000
- **공개:** 아래 GitHub Pages로 배포하면 https 주소에서 바로 동작

## GitHub Pages 배포 (공개 URL 만들기)

1. GitHub에서 **New repository** → 이름 예: `wonju-hospital-map`, **Public**으로 생성
2. 이 폴더의 파일 전체(`index.html`, `css/`, `js/`, `data/`, `vendor/`, `tools/`, `README.md`)를 업로드(Add file → Upload files) 후 Commit
3. 저장소 **Settings → Pages**에서 게시 소스를 `main` 브랜치의 `/ (root)` 폴더로 지정 → Save
4. 최대 10분쯤 뒤 `https://<GitHub 아이디>.github.io/wonju-hospital-map/` 에서 확인 (Settings → Pages의 **Visit site**)

참고: GitHub Docs, Creating a GitHub Pages site – https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site

## 데이터 갱신 (`tools/collect.py`)

표준 라이브러리만 사용합니다(Python 3.9 이상).

```bash
# ① 파일 방식: 공공데이터포털에서 zip을 받은 뒤
python3 tools/collect.py file "전국 병의원 및 약국 현황 2026.9.zip" --base 20260930

# ② API 방식: 공공데이터포털에서 '건강보험심사평가원_병원정보서비스' 활용신청(개발계정 자동승인) 후
export HIRA_SERVICE_KEY=발급받은_인증키      # 키는 코드·저장소에 넣지 않습니다
python3 tools/collect.py api --base 20261202
```

실행이 끝나면 결과 JSON의 SHA-256을 출력합니다. 같은 2026.9. 파일로 ①을 실행하면 위 무결성 값과 같아야 합니다.
API 방식은 서비스키가 없어 아직 실행해 보지 못했습니다(엔드포인트·파라미터는 공공데이터포털 명세 `apis.data.go.kr/B551182/hospInfoServicev2/getHospBasisList` 기준).

## 검증 결과 (2026. 12. 2.)

- **추출 재현성**: 브라우저(JavaScript)에서 추출한 JSON과, 같은 필드로 만든 CP949 zip을 `collect.py file`로 처리한 결과가 바이트 단위로 동일(SHA-256 일치)
- **배경 지도 테스트**(`tests/test_basemap.py`): 웹 주소로 열면 타일 요청에 Referer(`http://127.0.0.1:…/`)가 실림, 타일이 403이면 안내창 표시, 파일로 열면 타일 요청 0건·안내창 표시·515곳 정상 표시
- **기능 테스트**(Playwright, 헤드리스 Chromium): 전체 515곳 / 치과의원 111곳 / 소아청소년과 98곳 / 의원+소아청소년과 94곳 / '세브란스' 2곳 – 데이터에서 직접 센 값과 화면 표시가 모두 일치, 팝업 열림, 모바일(390px) 가로 스크롤 없음, 스크립트 오류 0건(배경 타일 요청은 테스트 환경에서 가짜 응답으로 대체)
- **좌표 표본 검증**(20곳, OpenStreetMap Nominatim 대조): 건물 단위로 대조된 13곳(같은 건물 1곳 포함) 모두 59m 이내, 7곳은 OSM에 건물번호·기관 정보가 없어 확인 불가, 명백한 위치 오류 0건

## 생성형 AI 활용 표기

| 도구 | 용도 | 검증 방식 |
|---|---|---|
| Claude (Anthropic) | 데이터 추출 스크립트·화면 코드 초안, 테스트 코드, 문서 초안 | 코드는 직접 실행·테스트, 수치는 원자료에서 다시 계산, 출처는 원문 링크를 열어 대조 |
| GitHub Copilot | 코드 작성 보조(이후 수정 작업에 사용 예정) | 반영 전 실행·테스트 |

## 라이선스·출처

- 데이터: 건강보험심사평가원, 공공데이터포털(공공누리 제1유형)
- 지도: © OpenStreetMap contributors (타일 사용 정책 https://operations.osmfoundation.org/policies/tiles/ 준수 – 저작자 표시, 대량 다운로드 없음)
- Leaflet 1.9.4 (BSD-2-Clause), Leaflet.markercluster 1.5.3 (MIT) – `vendor/` 폴더에 원본 라이선스 포함
