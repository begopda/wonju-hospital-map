"""collect.py file 모드 재현성 테스트: 브라우저에서 추출한 JSON과 같은 필드를 가진 가짜 zip을 만들어
   collect.py 를 돌렸을 때 원본과 바이트 단위로 같은 JSON(SHA-256 동일)이 나오는지 확인."""
import csv, io, json, zipfile, subprocess, hashlib, sys, os, tempfile
import pathlib
SITE = str(pathlib.Path(__file__).resolve().parents[1])
d = json.load(open(f"{SITE}/data/wonju_hospitals.json", encoding="utf-8"))
H = "암호화요양기호,요양기관명,종별코드,종별코드명,시도코드,시도코드명,시군구코드,시군구코드명,읍면동,우편번호,주소,전화번호,병원홈페이지,개설일자,총의사수,의과일반의 인원수,의과인턴 인원수,의과레지던트 인원수,의과전문의 인원수,치과일반의 인원수,치과인턴 인원수,치과레지던트 인원수,치과전문의 인원수,한방일반의 인원수,한방인턴 인원수,한방레지던트 인원수,한방전문의 인원수,조산사 인원수,좌표(X),좌표(Y)".split(",")
SH = ["암호화요양기호", "요양기관명", "진료과목코드", "진료과목코드명", "과목별 전문의수", "선택진료 의사수"]
def other(i):  # 원주가 아닌 행 (필터링되어야 함)
    return [f"OTHER{i}", f"타지역의원{i}", "31", "의원", "230000", "대구", "230002", "대구동구", "율하동", "41151",
            "대구광역시 동구 안심로 58, 3층", "053-000-0000", "", "2014-01-02", "3"] + ["0"] * 13 + ["128.6918945", "35.8698515"]
hrows, srows = [H], [SH]
for i, it in enumerate(d["items"]):
    if i % 50 == 0:
        hrows.append(other(i)); srows.append([f"OTHER{i}", "x", "01", "내과", "0", "0"])
    key = f"KEY{i:04d}"
    hrows.append([key, it[0], it[1], d["kinds"][it[1]], "320000", "강원", "320400", "원주시", "동", "26000",
                  d["addrPrefix"] + it[2], it[3], "", "2000-01-01", str(it[4])] + ["0"] * 13 + [repr(it[5]), repr(it[6])])
    for code in (it[7].split() if it[7] else []):
        srows.append([key, it[0], code, d["subjects"][code], "0", "0"])
def to_csv(rows):
    b = io.StringIO(); csv.writer(b, lineterminator="\r\n").writerows(rows); return b.getvalue().encode("cp949")
# 실제 파일처럼 zip 내부 파일명을 CP949(UTF-8 플래그 없음)로 기록
orig = zipfile.ZipInfo._encodeFilenameFlags
zipfile.ZipInfo._encodeFilenameFlags = lambda self: (self.filename.encode("cp949"), self.flag_bits & ~0x800)
tmp = tempfile.mkdtemp()
zp = os.path.join(tmp, "fixture.zip")
with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("1.병원정보서비스(2026.9.).csv", to_csv(hrows))
    z.writestr("2.약국정보서비스(2026.9.).csv", b"dummy")
    z.writestr("5.의료기관별상세정보서비스_03_진료과목정보(2026.9.).csv", to_csv(srows))
zipfile.ZipInfo._encodeFilenameFlags = orig
with zipfile.ZipFile(zp) as z:
    print("zip names (raw, flag):", [(n, i.flag_bits & 0x800) for n, i in zip(z.namelist(), z.infolist())][:1])
out = os.path.join(tmp, "out")
r = subprocess.run([sys.executable, f"{SITE}/tools/collect.py", "file", zp, "--base", "20260930", "--out", out], capture_output=True, text=True)
print(r.stdout, r.stderr)
new = open(os.path.join(out, "wonju_hospitals.json"), encoding="utf-8").read()
old = open(f"{SITE}/data/wonju_hospitals.json", encoding="utf-8").read()
print("IDENTICAL:", new == old, hashlib.sha256(new.encode()).hexdigest())
print("data.js identical:", open(os.path.join(out, "data.js"), encoding="utf-8").read() == open(f"{SITE}/data/data.js", encoding="utf-8").read())
