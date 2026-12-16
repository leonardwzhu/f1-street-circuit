"""Playwright WebGL smoke test. Run with python3 tests/onboard.py [node_modules].

The optional directory supplies leaflet@1.9.4 and three@0.128.0 for offline runs.
No live map, building or elevation service is needed.
"""
from pathlib import Path
from shutil import which
import sys

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PAGE = "http://localhost/index.html"
LEAFLET = "https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.*"
THREE = "https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"

# Only the test page gets this fixture and manual frame clock.
PROBE = """
window.startReplay=async()=>{
  const r=st.track,S=raceSetup(r),res=await simRaceBg(r,S,getMatch(),42);
  st.race={S,res};renderRace();
  const elements=[];
  for(let i=0;i<r.N;i+=12){
    const g=[[-2,35],[2,35],[2,52],[-2,52]].map(([d,l])=>{
      const p=obPos(r,i+d,l);
      return st.G.toLL([p.x,-p.z]);
    });
    elements.push({k:'b',id:i+1,bt:i%24?'office':'detached',g});
  }
  const get=cache.get.bind(cache);
  cache.get=k=>k.startsWith('v7:city:')?{elements,lu:1,far:1,furn:[],pt2:1,hw:[],rd:[]}:get(k);
  rp.t=4;ob.mute=true;localStorage.setItem('obtime','day');
  await openOnboard(res.cars.find(c=>c.grid===10).id);
  cancelAnimationFrame(ob.raf);clearTimeout(ob.idleT);
  if(!ob.ren)throw Error($('#obmsg').textContent);
  ob.play=false;obHud('min');
};
window.cityReady=()=>ob.spectators?.length&&ob.city.some(m=>m.name==='building details');
let ts=1000;
window.frame=(view,play=false)=>{
  ob.view=view;ob.play=play;ob.ui=-1000;
  obFrame(ts+=16);cancelAnimationFrame(ob.raf);
  const visible=ob.spectators.filter(c=>c.layers[0].visible);
  return {time:rp.t,groups:ob.spectators.length,visible:visible.length,
    cars:ob.list.length,position:ob.cam.position.toArray(),fov:ob.cam.fov,
    gear:ob.f.gear,wheelGear:ob.wheel?.userData.gear,triangles:ob.ren.info.render.triangles};
};
window.changeLight=()=>{
  const old=ob.scene.environment;
  $('#obtime').value='night';$('#obtime').onchange({target:$('#obtime')});
  return !!ob.scene.environment&&old!==ob.scene.environment;
};
"""

def run():
    html = (ROOT / "index.html").read_text().replace("/* ---------- boot ---------- */", PROBE)
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"),
                                     args=["--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": 800, "height": 520})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda msg: errors.append(msg.text)
                if "Shader Error" in msg.text else None)
        page.route("**/*", lambda route: route.abort())
        if len(sys.argv) > 1:
            modules = Path(sys.argv[1]).resolve()
            page.route(LEAFLET, lambda r: r.fulfill(
                path=modules / "leaflet/dist" / r.request.url.split("/")[-1]))
            page.route(THREE, lambda r: r.fulfill(path=modules / "three/build/three.min.js"))
        else:
            for url in (LEAFLET, THREE):
                page.route(url, lambda r: r.continue_())
        page.route(PAGE, lambda r: r.fulfill(body=html, content_type="text/html"))
        page.goto(PAGE + "#c=au-1953")
        page.evaluate("startReplay()")
        page.wait_for_function("cityReady()", timeout=90000)
        day = page.evaluate("frame('tcam')")
        print("T-cam", day, flush=True)
        assert day["cars"] == 22 and day["gear"] > 1 and day["triangles"] > 0
        assert 0 < day["visible"] < day["groups"]
        for width, height in [(800, 520), (390, 844), (844, 390)]:
            page.set_viewport_size({"width": width, "height": height})
            page.wait_for_function("""() => {
              const hud=document.querySelector('.hud').getBoundingClientRect();
              const bar=document.querySelector('#obscrub').getBoundingClientRect();
              const scrub=document.querySelector('#obt').getBoundingClientRect();
              const hit=document.elementFromPoint(scrub.x+scrub.width/2,scrub.y+scrub.height/2);
              return hit?.id==='obt' && hud.height>0 && hud.top>=0 && hud.bottom<=bar.top && hud.right<=innerWidth;
            }""")
        page.click("#obmore")
        assert page.locator("#obset").bounding_box()["y"] >= 0
        page.click("#obmore")
        cockpit = page.evaluate("frame('cockpit')")
        assert cockpit["wheelGear"] == day["gear"] and cockpit["time"] == day["time"]
        chase = page.evaluate("frame('chase',true)")
        assert chase["time"] > day["time"] and chase["position"] != day["position"]
        assert page.evaluate("changeLight()")
        page.wait_for_function("cityReady()", timeout=90000)
        night = page.evaluate("frame('tcam')")
        print("Night", night, flush=True)
        assert night["groups"] == day["groups"] and night["time"] == chase["time"]
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    run()
