"""Offline city generation and replacement checks. Use the same arguments as onboard.py."""
from pathlib import Path
from shutil import which
import sys

from playwright.sync_api import sync_playwright

from onboard import LEAFLET, PAGE, ROOT, THREE

PROBE = """
window.testCity=async()=>{
  const r=st.track,G=st.G;
  const check=(ok,msg)=>{if(!ok)throw Error(msg)};
  const look=cityLook();
  const styles=[[43.74,7.42],[1.29,103.86],[25.96,-80.23],[36.11,-115.17],[40.38,49.86]];
  check(new Set(styles.map(([lat0,lon0])=>cityLook({lat0,lon0}).kind)).size===styles.length,
    'Expected distinct regional styles');
  const horizon=style=>canvasTex(512,128,(x,w,h)=>skyline(x,w,h,style,true,()=>'#223344')).image.toDataURL();
  flatElev(r);ob.mute=true;
  localStorage.setItem('obtime','night');
  // Hold the tile response until the provisional city is visible.
  let release;
  tileCity=()=>new Promise(resolve=>{release=resolve});
  await openOnboard();
  cancelAnimationFrame(ob.raf);clearTimeout(ob.idleT);ob.play=false;
  const wait=async ready=>{
    for(let i=0;i<300;i++){if(ready())return;await new Promise(resolve=>setTimeout(resolve,30))}
    throw Error('City timed out '+$('#obmsg').textContent)
  };
  await wait(()=>ob.cityStats?.temporary);
  const before=ob.city.slice(),stats=ob.cityStats;
  check(stats.buildings>30&&stats.avenue>20,'Missing temporary streetscape');
  check(ob.scene.getObjectByName('city banners'),'Missing street banners');
  check(horizon(look)===horizon(look),'Unstable horizon');
  check(horizon(look)!==horizon(cityLook({lat0:1.29,lon0:103.86})),'Repeated skyline');
  if(look.kind==='strip')check(before.some(m=>m.name==='illuminated facades'),'Missing night lighting');
  const point=(i,d)=>{const p=obPos(r,i,d),[lat,lon]=G.toLL([p.x,-p.z]);return {lat,lon}};
  const roads=[],els=[];
  for(let i=0;i<r.N;i+=32){
    roads.push({type:'way',id:10000+i,tags:{highway:'residential',width:9},
      geometry:Array.from({length:14},(_,j)=>point(i+j,62))});
    const geometry=[point(i,34),point(i+4,34),point(i+4,48),point(i,48),point(i,34)];
    els.push({type:'way',id:i+1,tags:{building:'apartments',height:'24'},geometry});
  }
  release({els,rd:roads,hw:[]});
  await wait(()=>ob.cityStats&&!ob.cityStats.temporary);
  check(!before.some(m=>m.parent||ob.city.includes(m)),'Temporary meshes still present');
  check(ob.cityStats.buildings>0,'No mapped buildings');
  check(ob.pave?.size&&ob.flat.some(m=>m.name==='parked car wheels'),'Missing side streets');
  check(ob.city.every(m=>!m.geometry?.attributes.position||
    m.geometry.attributes.position.array.every(Number.isFinite)),'Non-finite scenery coordinates');
  const wet=standIns(r,{elements:[],temporary:true},()=>true,()=>1);
  check(!wet.avenue.length&&!wet.b.length&&!wet.t.length&&!wet.lawn.length,'Placed buildings or street furniture in water');
  return {kind:look.kind,temporary:stats.buildings,mapped:ob.cityStats.buildings,pavements:ob.pave.size}
}
"""

def run():
    html = (ROOT / "index.html").read_text().replace("/* ---------- boot ---------- */", PROBE)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"),
                                     args=["--enable-unsafe-swiftshader"])
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(e.stack))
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
        for track in ("mc-1929", "us-2023"):
            page.goto("about:blank")
            page.goto(PAGE + "#c=" + track)
            print(track, page.evaluate("testCity()"), flush=True)
        browser.close()
        assert not errors, errors


if __name__ == "__main__":
    run()
