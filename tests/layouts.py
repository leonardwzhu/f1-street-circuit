"""Run with python3 tests/layouts.py [path/to/leaflet/dist] using Playwright and Chromium.

Builds circuits on a made-up town (no street servers, tiles or WebGL) and checks the
search that designs them: the laps are legal, different from one another, the same every
time for the same seed, and better than the first laps the search starts from.
"""
from pathlib import Path
from shutil import which
import sys

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
LEAFLET = "https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/"
PAGE = "http://localhost/index.html"

CHECK = r"""
window.checkLayouts=async()=>{
  const check=(ok,why)=>{if(!ok)throw new Error(why)};
  /* a town 5 km across: a grid of side streets with every third one a main road, a curving river road and two diagonals */
  const b={s:40,w:-100,n:40.05,e:-99.94},el=[],ky=110540,kx=111320*Math.cos(40.025*Math.PI/180),
    at=(x,y)=>({lat:40.025+y/ky,lon:-99.97+x/kx}),ids=new Map(),id=(x,y)=>{const k=x.toFixed(1)+','+y.toFixed(1);if(!ids.has(k))ids.set(k,ids.size+1);return ids.get(k)},
    way=(pts,tags)=>el.push({type:'way',id:1000+el.length,nodes:pts.map(p=>id(...p)),geometry:pts.map(p=>at(...p)),tags}),
    R=rng(5),X=i=>i*170+60*Math.sin(i*1.7),Y=j=>j*150+40*Math.cos(j*2.1),n=13,P=(i,j)=>[X(i)+25*Math.sin(j*.9),Y(j)+25*Math.sin(i*.8)];
  for(let i=-n;i<=n;i++){const l=[];for(let j=-n;j<=n;j++)l.push(P(i,j));way(l,{highway:i%3?'residential':'secondary',lanes:i%3?'2':'4',name:'Street '+(i+n)})}
  for(let j=-n;j<=n;j++){const l=[];for(let i=-n;i<=n;i++)l.push(P(i,j));way(l,{highway:j%3?'residential':'primary',lanes:j%3?'2':'4',name:'Avenue '+(j+n)})}
  way(Array.from({length:2*n+1},(_,k)=>P(k-n,k-n)),{highway:'primary',lanes:'4',name:'Diagonal'});
  const G=buildGraph(slim({elements:el}),b);st.G=G;st.must=null;st.turns=0;st.fia=false;
  check(G.E.length>1200,'Town network '+G.E.length);
  /* the network survives the trip to a background thread */
  const g2=graphIn(structuredClone(graphOut(G)));check(g2.E.length===G.E.length&&g2.E[77].pts.length===G.E[77].pts.length&&g2.E[77].w===G.E[77].w&&g2.E[77].cls===G.E[77].cls&&g2.cs[9]===G.cs[9],'Network copy');
  const key=L=>L.map(c=>c.es.join()).join('|'),t0=performance.now();
  let told=0;const A=await findLaps(G,11,()=>true,n=>{told=n}),ms=performance.now()-t0;
  check(A.length>=6,'Only '+A.length+' layouts');check(told>3000,'Search stopped early: '+told);
  for(const c of A){
    check(c.L>=3400&&c.L<=7100,'Length '+c.L);check(!c.cross,'Crosses itself');
    /* a closed way round that uses no street and no junction twice */
    let v=null;const e0=G.E[c.es[0]],e1=G.E[c.es[1]];v=e0.b===e1.a||e0.b===e1.b?e0.a:e0.b;const v0=v,seen=new Set();
    for(const k of c.es){const e=G.E[k];check(e.a===v||e.b===v,'Streets not joined up');check(!seen.has(v),'Junction used twice');seen.add(v);v=e.a===v?e.b:e.a}
    check(v===v0,'Not closed');check(new Set(c.es).size===c.es.length,'Street used twice')}
  for(let i=0;i<A.length;i++)for(let j=0;j<i;j++){let s=0;for(const k of A[i].set)if(A[j].set.has(k))s+=G.elen[k];check(s<.75*Math.min(A[i].len,A[j].len),'Two layouts the same')}
  /* the same link, the same layouts: whatever the number of threads */
  const hc=Object.getOwnPropertyDescriptor(Navigator.prototype,'hardwareConcurrency');Object.defineProperty(navigator,'hardwareConcurrency',{value:2,configurable:true});
  const B=await findLaps(G,11,()=>true,()=>{});delete navigator.hardwareConcurrency;check(key(A)===key(B),'The same seed gave different layouts');
  /* worked on, the laps are better than the ones the search began with: more like a real circuit, with fewer big stops that have nowhere to run off */
  const W=Worker;window.Worker=undefined;const C=await findLaps(G,11,()=>true,()=>{});window.Worker=W;check(C.length>=3,'Without threads');
  const rl=refineLaps;let first=null;refineLaps=async(G,l)=>{first=l.slice();for(const c of l)c.worth=lapWorth(c);return{}};const D=await generate(G,11,{},()=>{});refineLaps=rl;
  const mean=(L,f)=>L.slice(0,5).reduce((a,c)=>a+f(c),0)/Math.min(5,L.length),ch=c=>charOf({flow:c.flow,km:c.L/1000,nt:c.C.length,med:c.med,fast:c.fast}),start=mean(first,lapWorth),end=mean(A,lapWorth);
  check(end>start+60,'Search gains '+start+' to '+end);
  /* a box of straight roads is no circuit; a lap that turns back on itself is */
  const box=charOf({km:4,nt:4,med:0,fast:0,flow:{big:4,turn:1,cornerPct:3,linked:0,tech:0,fill:1,straightPct:95}}),real=charOf({km:5,nt:18,med:4,fast:2,flow:{big:15,turn:3.6,cornerPct:24,linked:7,tech:0,fill:.5,straightPct:51}});
  check(box<.1&&real>1,'Character '+box+' '+real);
  /* must pass: every layout goes through the place */
  st.must={...(()=>{const q=at(600,-450);return{lat:q.lat,lon:q.lon}})(),name:'the market'};
  const M=await findLaps(G,11,()=>true,()=>{});st.must=null;check(M.length>=2,'Must pass: '+M.length);
  for(const c of M){let d=1e9;for(const p of c.raw)d=Math.min(d,Math.hypot(p[0]-600,p[1]+450));check(d<260,'Misses the place by '+d)}
  /* a place with no circuit in it (the streets too short a lap) says so, rather than failing */
  {const was=el.splice(0,el.length);for(let i=0;i<=5;i++){way([0,1,2,3,4,5].map(j=>[i*90,j*90]),{highway:'residential'});way([0,1,2,3,4,5].map(j=>[j*90,i*90]),{highway:'residential'})}
    const Z=buildGraph(slim({elements:el}),b);el.length=0;el.push(...was);check((await findLaps(Z,5,()=>true,()=>{})).length===0,'A lap where there is no room')}
  /* a newer build stops this one at once */
  const t1=performance.now(),N=await findLaps(G,12,()=>false,()=>{});check(!N.length&&performance.now()-t1<1500,'Did not stop');
  return{layouts:A.length,tried:told,ms:Math.round(ms),worth:[Math.round(start),Math.round(end)],character:+mean(A,ch).toFixed(2),turns:A.slice(0,5).map(c=>c.C.length)}};
/* ---------- boot ---------- */"""


def run():
    html = (ROOT / "index.html").read_text()
    assert html.count("/* ---------- boot ---------- */") == 1
    html = html.replace("/* ---------- boot ---------- */", CHECK)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        page = browser.new_page()
        page.set_default_timeout(120000)
        page.route("**/*", lambda route: route.abort())
        if len(sys.argv) > 1:
            dist = Path(sys.argv[1])
            page.route(LEAFLET + "leaflet.*", lambda route: route.fulfill(
                path=dist / route.request.url.split("/")[-1]))
        else:
            page.route(LEAFLET + "leaflet.*", lambda route: route.continue_())
        page.route(PAGE, lambda route: route.fulfill(body=html, content_type="text/html"))
        page.goto(PAGE + "#c=gb-1948")
        page.wait_for_function("window.checkLayouts")
        print("Layouts", page.evaluate("checkLayouts()"))
        browser.close()


if __name__ == "__main__":
    run()
