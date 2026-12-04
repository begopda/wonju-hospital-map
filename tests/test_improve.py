"""개선판(2026. 12. 5.) 테스트: ④ 지역(읍·면·동) 필터 ⑤ 내 위치 주변 거리순 보기.
기대값은 data/wonju_hospitals.json에서 파이썬으로 직접 계산하고, 화면 결과와 비교한다.
실행: python3 tests/test_improve.py  (Playwright + Chromium 필요)
"""
import json, math, pathlib, re, subprocess, sys, time
from collections import Counter
from playwright.sync_api import sync_playwright

SITE = str(pathlib.Path(__file__).resolve().parents[1])
d = json.load(open(f"{SITE}/data/wonju_hospitals.json", encoding="utf-8"))
NONE = "기타(주소에 동 표기 없음)"


def region_of(addr):
    m = re.search(r"원주시\s+(\S+[읍면])\s", addr)
    if m:
        return m.group(1)
    m = re.search(r"\(([^(),]*?동)(?:[,)\s]|$)", addr)
    return m.group(1) if m else NONE


def dist(lat1, lng1, lat2, lng2):
    R, r = 6371000, math.pi / 180
    a = math.sin((lat2 - lat1) * r / 2) ** 2 + math.cos(lat1 * r) * math.cos(lat2 * r) * math.sin((lng2 - lng1) * r / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


items = []
for a in d["items"]:
    addr = a[2][1:] if a[2].startswith("!") else d["addrPrefix"] + a[2]
    items.append(dict(name=a[0], cl=a[1], lng=a[5], lat=a[6], region=region_of(addr)))
rc = Counter(i["region"] for i in items)
ref = next(i for i in items if i["cl"] == "01")  # 기준점: 상급종합병원(원주세브란스기독병원)
exp = {
    "regions": len(rc),
    "region_sum": sum(rc.values()),
    "r_munmak": rc["문막읍"],
    "r_musil": rc["무실동"],
    "r_musil_clinic": sum(1 for i in items if i["region"] == "무실동" and i["cl"] == "31"),
    "r_none": rc[NONE],
    "near_first": ref["name"],
    "near_1km": sum(1 for i in items if dist(ref["lat"], ref["lng"], i["lat"], i["lng"]) <= 1000),
}
print("expected", exp)

srv = subprocess.Popen([sys.executable, "-m", "http.server", "8767", "--directory", SITE],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
res, errors = {}, []
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        # 배경 타일은 테스트 환경에서 가짜 응답(1x1 PNG)으로 대체
        png = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                            "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")

        def ctx_page(**kw):
            ctx = b.new_context(**kw)
            ctx.route("https://tile.openstreetmap.org/**", lambda r: r.fulfill(status=200, body=png, content_type="image/png"))
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            pg.goto("http://127.0.0.1:8767/index.html")
            pg.wait_for_timeout(800)
            return ctx, pg

        cnt = lambda pg: int(pg.inner_text("#count").replace(",", ""))

        # ① 지역 필터
        ctx, pg = ctx_page(viewport={"width": 1280, "height": 800})
        res["regions"] = pg.locator("#region option").count() - 1  # '전체 지역' 제외
        res["region_sum"] = pg.evaluate("""() => [...document.querySelectorAll('#region option')].slice(1)
              .reduce((s,o)=>s+parseInt(o.textContent.match(/\\((\\d+)\\)$/)[1]),0)""")
        pg.select_option("#region", "문막읍"); pg.wait_for_timeout(500); res["r_munmak"] = cnt(pg)
        pg.select_option("#region", "무실동"); pg.wait_for_timeout(500); res["r_musil"] = cnt(pg)
        res["zoom_after_region"] = pg.evaluate("() => window.__wonjuMap.zoom()")
        pg.click("#kind-none"); pg.check("#kind-groups input[value='31']", force=True); pg.wait_for_timeout(300)
        res["r_musil_clinic"] = cnt(pg)
        pg.click("#reset"); pg.wait_for_timeout(300)
        pg.select_option("#region", NONE); pg.wait_for_timeout(300); res["r_none"] = cnt(pg)
        pg.click("#reset"); pg.wait_for_timeout(300); res["reset_all"] = cnt(pg)
        ctx.close()

        # ② 내 위치 주변 – 위치 허용(기준 병원 좌표)
        ctx, pg = ctx_page(viewport={"width": 1280, "height": 800}, geolocation={"latitude": ref["lat"], "longitude": ref["lng"]},
                           permissions=["geolocation"])
        pg.click("#near-me"); pg.wait_for_timeout(1200)
        res["near_pressed"] = pg.get_attribute("#near-me", "aria-pressed")
        res["near_first"] = pg.evaluate("() => window.__wonjuMap.shown()[0].name")
        res["near_first_dist"] = pg.inner_text("#list li:first-child .dist")
        dists = pg.evaluate("() => window.__wonjuMap.shown().map(i=>i.dist)")
        res["near_sorted"] = all(dists[i] <= dists[i + 1] for i in range(len(dists) - 1))
        res["near_1km"] = sum(1 for x in dists if x <= 1000)
        res["near_status_1km"] = str(exp["near_1km"]) + "곳" in pg.inner_text("#near-status")
        res["me_dot"] = pg.locator(".me-dot").count()
        pg.click("#near-me"); pg.wait_for_timeout(300)
        res["near_off_dots"] = pg.locator(".me-dot").count()
        res["near_off_dist_badges"] = pg.locator("#list .dist").count()
        ctx.close()

        # ③ 원주에서 먼 위치(서울시청) → 거리순 정렬만, 안내문
        ctx, pg = ctx_page(viewport={"width": 1280, "height": 800}, geolocation={"latitude": 37.5663, "longitude": 126.9779},
                           permissions=["geolocation"])
        pg.click("#near-me"); pg.wait_for_timeout(1200)
        res["far_msg"] = "멀어" in pg.inner_text("#near-status")
        ctx.close()

        # ④ 위치 권한 거부
        ctx, pg = ctx_page(viewport={"width": 1280, "height": 800}, permissions=[])
        pg.click("#near-me"); pg.wait_for_timeout(1500)
        st = pg.inner_text("#near-status")
        res["denied_msg"] = ("거부" in st) or ("확인할 수 없습니다" in st) or ("초과" in st)
        res["denied_err_class"] = pg.evaluate("() => document.querySelector('#near-status').classList.contains('err')")
        ctx.close()

        # ⑤ 휴대폰 폭: 지도 위 '내 위치' 버튼 보임, 가로 스크롤 없음
        ctx, pg = ctx_page(viewport={"width": 390, "height": 844}, geolocation={"latitude": ref["lat"], "longitude": ref["lng"]},
                           permissions=["geolocation"])
        res["m_locate_visible"] = pg.is_visible(".locate-ctl")
        pg.click(".locate-ctl"); pg.wait_for_timeout(1200)
        res["m_locate_pressed"] = pg.get_attribute(".locate-ctl", "aria-pressed")
        res["m_hscroll"] = pg.evaluate("() => document.documentElement.scrollWidth > document.documentElement.clientWidth")
        ctx.close()
        b.close()
finally:
    srv.terminate()

print("result", res)
print("errors", errors)
ok = (res["regions"] == exp["regions"] and res["region_sum"] == 515 and res["r_munmak"] == exp["r_munmak"]
      and res["r_musil"] == exp["r_musil"] and res["zoom_after_region"] > 12 and res["r_musil_clinic"] == exp["r_musil_clinic"] and res["r_none"] == exp["r_none"]
      and res["reset_all"] == 515 and res["near_pressed"] == "true" and res["near_first"] == exp["near_first"]
      and res["near_first_dist"] == "0 m" and res["near_sorted"] and res["near_1km"] == exp["near_1km"] and res["near_status_1km"]
      and res["me_dot"] == 1 and res["near_off_dots"] == 0 and res["near_off_dist_badges"] == 0 and res["far_msg"]
      and res["denied_msg"] and res["denied_err_class"] and res["m_locate_visible"] and res["m_locate_pressed"] == "true"
      and not res["m_hscroll"] and not errors)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
