"""Do the steering, pedals and path of the cars agree? Two seeded laps of Monaco, every car, 60 steps a second, nothing drawn.

    python tests/inputs.py [page.html] [out.json]

Prints the counts; out.json also gets one car's lap (speed, steering, brake, throttle) for a plot."""
import json
import sys
from pathlib import Path
from shutil import which

from playwright.sync_api import sync_playwright

import onboard as O

RUN = r"""(()=>{
  const res=st.race.res,r=st.track,N=r.N,n0=res.cars.length,DT=1/60,t0=-T0-1,lead=res.order[0];
  const t1=lead.X[2*res.ncp],F=Math.min(Math.round((t1-t0)/DT),60*200),V=['x','z','v','sa','sh','fl','thr','brk','lat','yb','gr'],A={};
  for(const k of V)A[k]=new Float64Array(n0*F);
  const state={scene:ob.scene,cars:res.cars.map(()=>({userData:{wr:.337}})),follow:0};
  let id=0,f=0,raw=null;const pose=carPose,keep=wallKeep;let first=null;
  wallKeep=(r,p,y,fi)=>{const q=keep(r,p,y,fi);if(first&&q!==p)first.hit=true;return q};
  carPose=(m,p,fi,v,drs,dt,mode,draw)=>{const x=p.x,z=p.z,u=m.userData;first={hit:false};pose(m,p,fi,v,drs,dt,mode,draw);const q=state.cars.indexOf(m)*F+f;
    A.x[q]=p.x;A.z[q]=p.z;A.v[q]=v;A.sa[q]=u.sa;A.sh[q]=Math.hypot(p.x-x,p.z-z);A.yb[q]=first.hit?1:0;first=null;A.lat[q]=u.lat||0;A.gr[q]=9.81*(hAt(fi+1)-hAt(fi-1))/(2*DS)};
  const clock=performance.now();
  try{for(;f<F;f++){const t=t0+f*DT,T=raceStep(r,res,state,t,f?DT:0,false);
    for(const {c,s,m} of T.list){const q=c.id*F+f,u=m.userData,v=A.v[q],a=s.a||0;
      /* fl: 1 driving on the track, 2 in a slide, spin or crash (or just after), 0 anything else (grid, pits, out) */
      const odd=s.cl!=null||u.spinning||Math.abs(u.slide||0)>.003||Math.abs(u.correction||0)>.003||s.wk||s.lock>.25;
      A.fl[q]=s.state!=='run'||s.launch?(s.cl!=null?2:0):odd?2:1;
      if(u.thr!=null){A.thr[q]=u.thr;A.brk[q]=u.brk}
      else{A.thr[q]=a>.3||v>=VMAX-.5?1:a>-.5?.45:0;A.brk[q]=v>1&&a<-.5?Math.min(1,-a/45):0}}}}
  finally{carPose=pose;wallKeep=keep}
  const D=180/Math.PI,O={frames:0,shoved:0,shovedCrash:0,maxShove:0,maxShoveCrash:0,turnedByWall:0,steerOff:0,steerWorst:0,pedalsOff:0,both:0,saw:0,sawCars:0},W=3,H=60;
  const worst=[],kP=new Float64Array(n0*F),aP=new Float64Array(n0*F);
  for(let c=0;c<n0;c++){let ext=0,dir=0,turns=[],calm=0,sawn=0;
    for(let k=W*2;k<F-W*2;k++){const q=c*F+k,P=j=>({x:A.x[q+j],z:A.z[q+j]}),fl=A.fl[q];
      if(A.sh[q]>1e-4){if(fl===1){O.shoved++;if(A.sh[q]>O.maxShove){O.maxShove=A.sh[q];O.shoveAt=[c,+(t0+k*DT).toFixed(2)]}}else{O.shovedCrash++;O.maxShoveCrash=Math.max(O.maxShoveCrash,A.sh[q])}}
      else if(A.yb[q]&&fl===1)O.turnedByWall++;
      const d=(i,j)=>Math.hypot(A.x[q+i]-A.x[q+j],A.z[q+i]-A.z[q+j]);
      kP[q]=routeBend(P(-W),P(0),P(W));aP[q]=(d(2*W,W)+d(W,0)-d(0,-W)-d(-W,-2*W))/(4*(W*DT)**2)*1;
      calm=fl===1?calm+1:0;
      /* a turning point of the steering: back by more than a quarter of a degree at the road wheels */
      const s=A.sa[q]*D;if(!dir){dir=1;ext=s}if((s-ext)*dir>0)ext=s;else if((ext-s)*dir>.25){dir=-dir;ext=s;turns.push(k)}
      while(turns.length&&turns[0]<=k-H)turns.shift();
      if(calm<30||A.v[q]<5||k>F-10)continue;O.frames++;
      const e=Math.abs(s-Math.atan(SNAP.WB*kP[q])*D);if(e>2)O.steerOff++;if(e>O.steerWorst){O.steerWorst=e;O.steerAt=[c,+(t0+k*DT).toFixed(2)]}
      if(calm>60&&turns.length>3){O.saw++;sawn=1}
      /* the pedals against what the car does: a: its speed's rate of change, over a tenth of a second; coast: what it would be off both pedals */
      const v=A.v[q],a=aP[q],coast=-drag(v,0)/MASS-A.gr[q],T=A.thr[q],B=A.brk[q],need=(a-coast)/Math.min(15,PWHEEL/MASS/v);
      const off=T>.1&&a<coast-1.5||B>.05&&a>coast+1.5||B<.02&&a<coast-2.5||T<.05&&a>coast+2.5||T>.9&&need<.5||T<.35&&need>.75;
      if(off)O.pedalsOff++;if(T>.9&&B>.9)O.both++}
    O.sawCars+=sawn}
  O.cars=n0;O.lapsTo=+t1.toFixed(1);O.secs=+((performance.now()-clock)/1000).toFixed(1);
  O.wins=res.order.slice(0,5).map(c=>c.code+' '+(c.X[c.nv-1]).toFixed(4));O.incs=res.cars.flatMap(c=>c.incs.filter(I=>I.t0<t1).map(I=>[c.id,I.kind,+I.t0.toFixed(1)]));O.scs=res.scs.map(x=>[x.t0,x.t1,x.mode]).slice(0,3);
  const c=window.CAR??lead.id,a=Math.round((res.cars[c].X[res.ncp]-t0)/DT),b=Math.min(F-7,Math.round((res.cars[c].X[2*res.ncp]-t0)/DT)),S={car:c,code:res.cars[c].code};
  for(const k of ['v','sa','thr','brk'])S[k]=Array.from(A[k].slice(c*F+a,c*F+b),x=>+x.toFixed(4));
  S.k=Array.from(kP.slice(c*F+a,c*F+b),x=>+x.toFixed(5));S.a=Array.from(aP.slice(c*F+a,c*F+b),x=>+x.toFixed(2));
  window.A=A;window.kP=kP;window.aP=aP;window.AF=F;window.At0=t0;
  return {O,S}})()"""
SEED = """(()=>{let s=12345;Math.random=()=>{s|=0;s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296};
try{localStorage.setItem('wx','dry');localStorage.setItem('obtime','day')}catch(e){}})()"""


def main():
    page_file = Path(sys.argv[1]) if len(sys.argv) > 1 else O.ROOT / "index.html"
    html = page_file.read_text().replace("/* ---------- boot ---------- */", O.PROBE + "\nwindow.EV=s=>eval(s);")
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=which("chromium"), args=["--enable-unsafe-swiftshader"])
        p = b.new_page(viewport={"width": 320, "height": 180})
        p.set_default_timeout(300000)
        p.add_init_script(SEED)
        p.route("**/*", lambda r: r.abort())
        for u in (O.LEAFLET, O.THREE):
            p.route(u, lambda r: r.continue_())
        p.route(O.PAGE, lambda r: r.fulfill(body=html, content_type="text/html"))
        p.goto(O.PAGE + "#c=mc-1929")
        p.evaluate("prepareRace()")
        p.evaluate("startReplay()")
        p.evaluate("EV('cancelAnimationFrame(ob.raf);ob.play=false;1')")
        p.wait_for_function("EV('!!ob.walls&&ob.walls.r===st.track')", timeout=120000)
        out = p.evaluate("s=>EV(s)", RUN)
        if len(sys.argv) > 3:
            out["X"] = p.evaluate("s=>EV(s)", Path(sys.argv[3]).read_text())
        b.close()
    for k, v in out["O"].items():
        print(f"{k:14} {v}")
    if "X" in out:
        print(json.dumps(out["X"]))
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(json.dumps(out))


if __name__ == "__main__":
    main()
