import json, subprocess, time, sys, os
from playwright.sync_api import sync_playwright
import pathlib
SITE=str(pathlib.Path(__file__).resolve().parents[1])
d=json.load(open(f"{SITE}/data/wonju_hospitals.json",encoding="utf-8")); it=d["items"]
exp={
 "all":len(it),
 "dental51":sum(1 for a in it if a[1]=="51"),
 "subj11":sum(1 for a in it if "11" in a[7].split()),
 "q세브란스":sum(1 for a in it if "세브란스" in a[0].replace(" ","")),
 "clinic31_subj11":sum(1 for a in it if a[1]=="31" and "11" in a[7].split()),
}
print("expected",exp)
srv=subprocess.Popen([sys.executable,"-m","http.server","8765","--directory",SITE],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res={}; errors=[]
try:
  with sync_playwright() as p:
    b=p.chromium.launch()
    pg=b.new_page(viewport={"width":1280,"height":800})
    pg.on("pageerror",lambda e: errors.append(str(e)))
    pg.on("console",lambda m: errors.append(m.text) if m.type=="error" and "tile.openstreetmap" not in m.text and "ERR_" not in m.text else None)
    pg.goto("http://127.0.0.1:8765/index.html"); pg.wait_for_timeout(800)
    cnt=lambda: int(pg.inner_text("#count").replace(",",""))
    res["all"]=cnt(); res["list_all"]=pg.locator("#list li button").count()
    pg.click("#kind-none"); pg.wait_for_timeout(200); res["none"]=cnt(); res["empty_msg"]=pg.locator(".empty").count()
    pg.check("#kind-groups input[value='51']", force=True); pg.wait_for_timeout(200); res["dental51"]=cnt()
    pg.click("#kind-all"); pg.select_option("#subject","11"); pg.wait_for_timeout(200); res["subj11"]=cnt()
    pg.click("#kind-none"); pg.check("#kind-groups input[value='31']", force=True); pg.wait_for_timeout(200); res["clinic31_subj11"]=cnt()
    pg.click("#reset"); pg.fill("#q","세브란스"); pg.wait_for_timeout(400); res["q세브란스"]=cnt()
    pg.locator("#list li button").first.click(); pg.wait_for_timeout(1500)
    res["popup"]=pg.locator(".leaflet-popup-content h3").inner_text() if pg.locator(".leaflet-popup-content h3").count() else None
    pg.click("#reset"); pg.wait_for_timeout(300)
    res["markers_or_clusters_visible"]=pg.locator(".leaflet-marker-icon").count()
    res["subject_options"]=pg.locator("#subject option").count()-1
    pg.screenshot(path="/tmp/desktop.png")
    m=b.new_page(viewport={"width":390,"height":844}, is_mobile=True, has_touch=True)
    m.goto("http://127.0.0.1:8765/index.html"); m.wait_for_timeout(600)
    res["mobile_panel_hidden"]= m.evaluate("getComputedStyle(document.getElementById('panel')).transform")!='none'
    m.click("#sheet-toggle"); m.wait_for_timeout(400)
    res["mobile_panel_open"]= m.evaluate("document.getElementById('panel').classList.contains('open')")
    res["mobile_toggle_text"]= m.inner_text("#sheet-toggle")
    res["mobile_hscroll"]= m.evaluate("document.documentElement.scrollWidth > window.innerWidth")
    m.locator("#list li button").nth(3).scroll_into_view_if_needed()
    res["mobile_list_visible"]= m.locator("#list li button").nth(3).is_visible()
    btn=m.locator("#sheet-toggle").bounding_box(); last=m.locator(".panel-foot details").bounding_box()
    m.screenshot(path="/tmp/mobile.png")
    b.close()
finally:
  srv.terminate()
print("result",res); print("errors",errors)
ok=all(res[k]==v for k,v in exp.items()) and res["none"]==0 and res["popup"] and not errors and res["subject_options"]==len(d["subjects"])
print("PASS" if ok else "FAIL")
