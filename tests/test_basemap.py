"""배경 지도(OSM 타일) 동작 테스트
 ① 웹 주소(http)로 열면 타일 요청에 Referer가 실리고 안내창이 숨겨지는지
 ② 타일이 403으로 막히면 '불러오지 못했습니다' 안내가 뜨는지
 ③ 파일(file://)로 열면 타일을 아예 요청하지 않고 실행 방법 안내가 뜨는지(마커·목록은 정상)
 (테스트 환경은 외부 인터넷이 막혀 있어 타일 응답은 가짜 PNG/403으로 대신한다)"""
import base64, pathlib, subprocess, sys, time
from playwright.sync_api import sync_playwright
SITE = pathlib.Path(__file__).resolve().parents[1]
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=")
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8766", "--bind", "127.0.0.1", "--directory", str(SITE)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
res, errors = {}, []
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        # ① http + 타일 정상
        pg = b.new_page(); refs = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        def ok(route, req):
            refs.append(req.headers.get("referer")); route.fulfill(status=200, content_type="image/png", body=PNG)
        pg.route("https://tile.openstreetmap.org/**", ok)
        pg.goto("http://127.0.0.1:8766/index.html"); pg.wait_for_timeout(1500)
        res["http_tile_requests"] = len(refs)
        res["http_referer"] = sorted(set(refs))
        res["http_notice_hidden"] = pg.locator("#map-notice").is_hidden()
        res["http_count"] = pg.inner_text("#count")
        # ② http + 타일 403
        pg2 = b.new_page()
        pg2.route("https://tile.openstreetmap.org/**", lambda r, q: r.fulfill(status=403, body="blocked"))
        pg2.goto("http://127.0.0.1:8766/index.html"); pg2.wait_for_timeout(1500)
        res["blocked_notice_error_visible"] = pg2.locator("#notice-error").is_visible()
        # ③ file://
        pg3 = b.new_page(); file_reqs = []
        pg3.on("pageerror", lambda e: errors.append(str(e)))
        pg3.route("https://tile.openstreetmap.org/**", lambda r, q: (file_reqs.append(q.url), r.abort()))
        pg3.goto((SITE / "index.html").as_uri()); pg3.wait_for_timeout(1500)
        res["file_tile_requests"] = len(file_reqs)
        res["file_notice_visible"] = pg3.locator("#notice-file").is_visible()
        res["file_count"] = pg3.inner_text("#count")
        res["file_markers"] = pg3.locator(".leaflet-marker-icon").count()
        pg3.screenshot(path="/tmp/file_mode.png")
        pg3.click("#notice-close"); res["file_notice_closable"] = pg3.locator("#map-notice").is_hidden()
        b.close()
finally:
    srv.terminate()
print(res); print("errors", errors)
ok = (res["http_tile_requests"] > 0 and res["http_referer"] == ["http://127.0.0.1:8766/"] and res["http_notice_hidden"]
      and res["blocked_notice_error_visible"] and res["file_tile_requests"] == 0 and res["file_notice_visible"]
      and res["file_count"] == "515" and res["file_markers"] > 0 and res["file_notice_closable"] and not errors)
print("PASS" if ok else "FAIL")
