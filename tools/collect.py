#!/usr/bin/env python3
"""원주시 의료기관 데이터 수집기 → data/wonju_hospitals.json, data/data.js

두 가지 방식을 지원한다. 결과 JSON 형식은 동일하다.

1) file 모드 (서비스키 불필요, 이번 결과물에 사용)
   공공데이터포털 「건강보험심사평가원_전국 병의원 및 약국 현황」(https://www.data.go.kr/data/15051059/fileData.do)
   zip을 내려받아 경로를 넘긴다. zip 안의
     - 1.병원정보서비스(YYYY.M.).csv            : 기관 기본정보·좌표
     - 5.의료기관별상세정보서비스_03_진료과목정보(...).csv : 진료과목
   를 읽어 시군구코드 320400(원주시)만 추출한다. CSV 인코딩은 CP949(EUC-KR).

     python3 tools/collect.py file "전국 병의원 및 약국 현황 2026.9.zip" --base 20260930

2) api 모드 (기획서 원안: 병원정보서비스 Open API)
   https://apis.data.go.kr/B551182/hospInfoServicev2/getHospBasisList
   서비스키는 코드·저장소에 넣지 않고 환경변수 HIRA_SERVICE_KEY 로만 받는다.
   진료과목은 dgsbjtCd 파라미터로 과목별 조회를 반복해 기관명+주소로 매칭한다.

     export HIRA_SERVICE_KEY=발급받은_일반_인증키
     python3 tools/collect.py api --base 20261202

외부 라이브러리 없이 표준 라이브러리만 사용한다.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

WONJU_SGGU = "320400"   # 원주시 시군구코드 (병원정보서비스 시군구코드 기준)
GANGWON_SIDO = "320000"
ADDR_PREFIX = "강원특별자치도 원주시 "
API_URL = "https://apis.data.go.kr/B551182/hospInfoServicev2/getHospBasisList"
FIELDS = ["name", "clCd", "addr", "tel", "drTot", "x", "y", "subjects"]


# ---------------------------------------------------------------- 공통
def num7(v):
    """좌표를 소수점 7자리로 반올림 (브라우저 toFixed(7) 과 같은 결과)."""
    f = float(f"{float(v):.7f}")
    return int(f) if f.is_integer() else f


def short_addr(addr):
    return addr[len(ADDR_PREFIX):] if addr.startswith(ADDR_PREFIX) else "!" + addr


def js_key_order(d):
    """JSON.stringify 의 객체 키 순서(정수형 키 오름차순 → 나머지 삽입 순서)를 재현."""
    def is_index(k):
        return k.isdigit() and (k == "0" or not k.startswith("0"))
    ints = sorted((k for k in d if is_index(k)), key=int)
    rest = [k for k in d if not is_index(k)]
    return {k: d[k] for k in ints + rest}


def dump(base, kinds, subjects, items):
    j = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
    lines = ['{"base":' + j(base) + ',"addrPrefix":' + j(ADDR_PREFIX) + ',"fields":' + j(FIELDS) +
             ',"kinds":' + j(js_key_order(kinds)) + ',"subjects":' + j(js_key_order(subjects)) + ',"items":[']
    for i, it in enumerate(items):
        lines.append(j(it) + ("," if i < len(items) - 1 else ""))
    lines.append("]}")
    return "\n".join(lines) + "\n"


def write_outputs(text, outdir):
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "wonju_hospitals.json"), "w", encoding="utf-8") as f:
        f.write(text)
    with open(os.path.join(outdir, "data.js"), "w", encoding="utf-8") as f:
        f.write("// 자동 생성: tools/collect.py 출력과 동일한 데이터 (file:// 로 열어도 동작하도록 JS로 감쌈)\n")
        f.write("window.WONJU_DATA = " + text.rstrip("\n") + ";\n")
    data = json.loads(text)
    print(f"저장 완료: {outdir}/wonju_hospitals.json, data.js  ({len(data['items'])}곳)")
    print("SHA-256:", hashlib.sha256(text.encode("utf-8")).hexdigest())


# ---------------------------------------------------------------- file 모드
def read_csv_from_zip(zf, startswith):
    names = [n for n in zf.namelist()]
    decoded = {}
    for raw in names:
        info = zf.getinfo(raw)
        # zip 내부 파일명이 CP949로 저장된 경우 복원
        name = raw if info.flag_bits & 0x800 else raw.encode("cp437", errors="ignore").decode("cp949", errors="ignore")
        decoded[name] = raw
    hit = [n for n in decoded if os.path.basename(n).startswith(startswith)]
    if not hit:
        sys.exit(f"zip 안에서 '{startswith}' 로 시작하는 파일을 찾지 못했습니다: {list(decoded)}")
    text = zf.read(decoded[hit[0]]).decode("cp949")
    return list(csv.reader(io.StringIO(text, newline="")))


def from_file(zip_path, base):
    with zipfile.ZipFile(zip_path) as zf:
        hosp = read_csv_from_zip(zf, "1.병원정보서비스")
        subj = read_csv_from_zip(zf, "5.의료기관별상세정보서비스_03_진료과목정보")

    H = hosp[0]
    c = {name: H.index(name) for name in ["암호화요양기호", "요양기관명", "종별코드", "종별코드명", "시군구코드",
                                         "주소", "전화번호", "총의사수", "좌표(X)", "좌표(Y)"]}
    rows = [r for r in hosp[1:] if len(r) == len(H) and r[c["시군구코드"]] == WONJU_SGGU]
    keys = {r[c["암호화요양기호"]] for r in rows}

    SH = subj[0]
    sk, sc, sn = SH.index("암호화요양기호"), SH.index("진료과목코드"), SH.index("진료과목코드명")
    by_inst, subjects = {}, {}
    for r in subj[1:]:
        if len(r) == len(SH) and r[sk] in keys:
            by_inst.setdefault(r[sk], []).append(r[sc])
            subjects.setdefault(r[sc], r[sn])

    kinds, items = {}, []
    for r in rows:
        kinds.setdefault(r[c["종별코드"]], r[c["종별코드명"]])
        items.append([r[c["요양기관명"]], r[c["종별코드"]], short_addr(r[c["주소"]]), r[c["전화번호"]],
                      int(r[c["총의사수"]] or 0), num7(r[c["좌표(X)"]]), num7(r[c["좌표(Y)"]]),
                      " ".join(by_inst.get(r[c["암호화요양기호"]], []))])
    return dump(base, kinds, subjects, items)


# ---------------------------------------------------------------- api 모드
def api_call(key, **params):
    q = {"ServiceKey": key, "pageNo": 1, "numOfRows": 1000, "sidoCd": GANGWON_SIDO, "sgguCd": WONJU_SGGU}
    q.update(params)
    url = API_URL + "?" + urllib.parse.urlencode(q, safe="%")
    with urllib.request.urlopen(url, timeout=30) as resp:
        root = ET.fromstring(resp.read())
    code = root.findtext("./header/resultCode")
    if code not in ("00", "0", None):
        sys.exit(f"API 오류 {code}: {root.findtext('./header/resultMsg')}")
    total = int(root.findtext("./body/totalCount") or 0)
    return total, [{ch.tag: (ch.text or "") for ch in item} for item in root.iter("item")]


def api_all(key, **params):
    out, page = [], 1
    while True:
        total, got = api_call(key, pageNo=page, **params)
        out += got
        if len(out) >= total or not got:
            return out
        page += 1
        time.sleep(0.2)


# 병원정보서비스 진료과목코드 (활용가이드 코드표 기준) – 조회 반복용
SUBJECT_CODES = [f"{i:02d}" for i in range(0, 27)] + [f"{i}" for i in range(50, 62)] + [f"{i}" for i in range(80, 89)]


def from_api(base):
    key = os.environ.get("HIRA_SERVICE_KEY")
    if not key:
        sys.exit("환경변수 HIRA_SERVICE_KEY 가 없습니다. 공공데이터포털에서 '건강보험심사평가원_병원정보서비스' 활용신청 후 설정하세요.")
    base_list = api_all(key)
    ident = lambda d: (d.get("yadmNm", ""), d.get("addr", ""))
    subjects_by, subj_names = {}, {}
    for code in SUBJECT_CODES:
        for d in api_all(key, dgsbjtCd=code):
            subjects_by.setdefault(ident(d), []).append(code)
        time.sleep(0.2)
    kinds, items = {}, []
    for d in base_list:
        kinds.setdefault(d.get("clCd", ""), d.get("clCdNm", ""))
        items.append([d.get("yadmNm", ""), d.get("clCd", ""), short_addr(d.get("addr", "")), d.get("telno", ""),
                      int(d.get("drTotCnt") or 0), num7(d.get("XPos") or 0), num7(d.get("YPos") or 0),
                      " ".join(subjects_by.get(ident(d), []))])
    # API 응답에는 진료과목 '이름'이 없으므로 기존 데이터의 코드표를 재사용
    try:
        with open(os.path.join(os.path.dirname(__file__), "..", "data", "wonju_hospitals.json"), encoding="utf-8") as f:
            subj_names = json.load(f)["subjects"]
    except OSError:
        pass
    used = {c for it in items for c in it[7].split()}
    return dump(base, kinds, {c: subj_names.get(c, c) for c in used}, items)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", choices=["file", "api"])
    ap.add_argument("zip", nargs="?", help="file 모드: 전국 병의원 및 약국 현황 zip 경로")
    ap.add_argument("--base", required=True, help="데이터 기준일 YYYYMMDD (화면에 표시)")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data"))
    a = ap.parse_args()
    if a.source == "file":
        if not a.zip:
            ap.error("file 모드에는 zip 경로가 필요합니다.")
        text = from_file(a.zip, a.base)
    else:
        text = from_api(a.base)
    write_outputs(text, a.out)


if __name__ == "__main__":
    main()
