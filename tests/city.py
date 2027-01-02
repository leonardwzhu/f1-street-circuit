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
    els.push({type:'way',id:i+1,tags:{building:'apartments',height:'24',min_height:i%96?'0':'6.25'},geometry});
  }
  // A crossing with just two mapped points and a reverse-digitised approach.
  const i=Math.round(r.N*.27),p=obPos(r,i,0);
  const xy=(d,f=0)=>[p.x+p.dz*d+p.dx*f,-p.z+p.dx*d-p.dz*f];
  const cross=d=>{const [lat,lon]=G.toLL(xy(d));return {lat,lon}};
  const bridge={cls:'motorway',w:12,br:true,pts:[xy(-65),xy(65)]};
  const approach={cls:'motorway_link',w:12,pts:[xy(235,8),xy(65)]};
  const near=(x,y)=>[Math.abs((x-p.x)*p.dz+(y+p.z)*p.dx)-8,i];
  const plans=roadDecks([bridge,approach],new Set(),v=>v.join(','),r,near);
  const deck=plans.get(bridge),ramp=plans.get(approach);
  check(deck.over&&deck.z.every((z,j)=>near(...deck.pts[j])[0]>0||z-deckDepth>=5.6),
    'Insufficient clearance on a sparse bridge');
  check(Math.abs(deck.z.at(-1)-ramp.z.at(-1))<1e-5&&ramp.z[0]<.01,'Disconnected ramp');
  check(deck.endNormal.every((v,k)=>Math.abs(v+ramp.endNormal[k])<1e-5),'Open joint');
  check(ramp.z.every((v,j)=>!j||Math.abs(v-ramp.z[j-1])<=.056*(ramp.s[j]-ramp.s[j-1])),
    'Abrupt ramp grade');
  // Layers only order roads that cross: over a street on the ground one storey is enough, over another bridge it takes two.
  {const q=(x,y)=>[p.x+x,-p.z+y],far=()=>[99,0],st0={cls:'secondary',w:12,pts:[q(0,-90),q(0,90)]},low={cls:'secondary',w:12,br:true,ly:1,pts:[q(0,-90),q(0,90)]},high={cls:'motorway',w:12,br:true,ly:2,pts:[q(-90,0),q(90,0)]};
    const top=E=>{const P=roadDecks(E,new Set(),v=>v.join(','),r,far),a=P.get(E[0]),b=P.get(E[1]),m=a.pts.findIndex(v=>Math.abs(v[0]-p.x)<2.1),n=b.pts.findIndex(v=>Math.abs(v[1]+p.z)<4.1);return [a.z[m]-b.z[n],Math.max(...a.z)-Math.min(...a.ground)]};
    const one=top([high,st0]),two=top([high,low]);
    check(one[0]>5.5&&one[1]<10+Math.max(...high.pts.map(v=>tH(...v)))-Math.min(...high.pts.map(v=>tH(...v))),'One storey '+one);check(two[0]>=6.5&&two[0]<11,'Bridge over a bridge '+two)}
  const hw=[{type:'way',id:8009,tags:{highway:'motorway',bridge:'yes',layer:'1',lanes:'3',width:'12'},
    geometry:[cross(-65),cross(65)]}];
  // A tall building mapped under the far end of that bridge.
  {const q=[[40,-5],[50,-5],[50,5],[40,5],[40,-5]].map(([d,f])=>{const [lat,lon]=G.toLL(xy(d,f));return {lat,lon}});
    els.push({type:'way',id:9999,tags:{building:'office',height:'60'},geometry:q})}
  // Important buildings, 40 m clear of the circuit, and one of them mapped twice: a U-shaped ministry and its nameless copy from the map tiles.
  const X1=Math.max(...r.S.map(q=>q[0]))+40,Y1=(Math.min(...r.S.map(q=>q[1]))+Math.max(...r.S.map(q=>q[1])))/2-300,Z={};
  {const put=(id,P,tags)=>{els.push({type:'way',id,tags:{building:'yes',...tags},geometry:[...P,P[0]].map(q=>{const [lat,lon]=G.toLL([X1+q[0],Y1+q[1]]);return {lat,lon}})})},
      rect=(x,y,w,l)=>[[x,y],[x+w,y],[x+w,y+l],[x,y+l]];
    [['hall',{amenity:'townhall',start_date:'1890'},30,46,15],['museum',{tourism:'museum',start_date:'1905'},40,60,17],['modern museum',{tourism:'museum',start_date:'1999'},40,60,17],['theatre',{amenity:'theatre',start_date:'1912'},34,48,15],
      ['station',{building:'train_station',start_date:'1890'},26,70,9],['hospital',{building:'hospital',start_date:'1990'},30,76,27],['court',{amenity:'courthouse',start_date:'1972'},34,60,22],['synagogue',{building:'synagogue',start_date:'1895'},24,34,13],
      ['mosque',{building:'mosque'},26,26,11],['old bank',{historic:'building',name:'Union Bank',start_date:'1910'},26,26,16],['memorial',{historic:'monument',start_date:'1920'},9,9,14]].forEach(([n,t,w,l,h],k)=>{
        const x=k%2*70,y=Math.floor(k/2)*95;Z[n]=[x,y,w,l];put(7200+k,rect(x,y,w,l),{name:n,height:String(h),...t})});
    const U=[[0,-95],[60,-95],[60,-81],[14,-81],[14,-49],[60,-49],[60,-35],[0,-35]];
    put(7300,U,{building:'government',name:'Ministry','building:levels':'5'});put(-1000000077,U,{height:'24'})}
  const [building]=cityEls({elements:[{type:'way',id:7100,geometry:els[0].geometry,
    tags:{building:'apartments',height:'50 ft',min_height:"12' 6", 'roof:shape':'gabled','roof:height':'4'}}]});
  check(Math.abs(building.h-15.24)<.001&&Math.abs(building.mh-3.81)<.001,'Building units');
  const outline=[[0,0],[30,0],[30,10],[10,10],[10,20],[0,20]].map(q=>new THREE.Vector2(...q));
  for(const rs of ['gabled','hipped','pyramidal']){
    const extra=[];
    roofOf({...building,rs},outline,12,12,new THREE.Color('red'),extra);
    const a=extra[0].g.attributes.position;
    let area=0,peak=0;
    for(let j=0;j<a.count;j+=3){
      const x=k=>a.getX(j+k),z=k=>a.getZ(j+k);
      area+=Math.abs((x(1)-x(0))*(z(2)-z(0))-(z(1)-z(0))*(x(2)-x(0)))/2;
      check(x(0)+x(1)+x(2)<=30.001||z(0)+z(1)+z(2)>=-30.001,'Roof over recess');
      peak=Math.max(peak,a.getY(j),a.getY(j+1),a.getY(j+2))
    }
    check(Math.abs(area-400)<.01&&Math.abs(peak-16)<.01,'Incomplete '+rs+' roof');
    extra.forEach(({g})=>g.dispose())
  }
  release({els,rd:roads,hw});
  await wait(()=>ob.cityStats&&!ob.cityStats.temporary);
  check(!before.some(m=>m.parent||ob.city.includes(m)),'Temporary meshes still present');
  check(ob.cityStats.buildings>0,'No mapped buildings');
  // None of those is a plain box: each has windows, columns, a clock, steps or a dome on it. The same buildings as plain blocks have 30 to 780
  // corners with their parapets and roof plant; these have 840 to 2,600.
  {const n={};for(const k in Z)n[k]=0;for(const m of ob.city){const a=m.geometry?.attributes.position;if(!a||m.isInstancedMesh)continue;for(let j=0;j<a.count;j++){const x=a.getX(j)-X1,y=-a.getZ(j)-Y1;for(const k in Z){const [u,v,w,l]=Z[k];if(x>u-7&&x<u+w+7&&y>v-7&&y<v+l+7)n[k]++}}}
    window.pubN=n;
    for(const [k,min] of [['hall',1500],['museum',1000],['theatre',1000],['station',1500],['hospital',650],['court',1200],['synagogue',1000],['mosque',1000],['old bank',900],['memorial',500]])check(n[k]>min,'A plain box for the '+k+': '+n[k]);
    const built=new Set([...ob.cityData.built].map(b=>b.id));check(built.has(7300)&&!built.has(-1000000077),'A ministry drawn as its nameless copy')}
  check(ob.pave?.size&&ob.flat.some(m=>m.name==='parked car wheels'),'Missing side streets');
  // (A freeway bridge here is a concrete box with plain barriers; steel beams are for the east of North America.)
  check(!ob.flat.some(o=>o.name==='bridge girders and rails'),'Steel beams under a concrete bridge');
  for(const name of ['bridge deck and barriers','bridge soffits','road bridge piers','freeway surface']){
    const m=ob.flat.find(o=>o.name===name);
    check(m&&m.geometry.attributes.position.array.every(Number.isFinite),'Invalid '+name);
    if(m.instanceMatrix)check(m.instanceMatrix.array.every(Number.isFinite),'Invalid pier transform')
  }
  check(ob.city.some(m=>{
    const a=m.geometry?.attributes.position;
    if(!a||m.geometry.index)return false;
    for(let j=0;j+2<a.count;j+=3){
      if(a.getY(j)===6.25&&a.getY(j+1)===6.25&&a.getY(j+2)===6.25)return true
    }
    return false
  }),'No underside at the mapped minimum building height');
  check(ob.city.every(m=>!m.geometry?.attributes.position||
    m.geometry.attributes.position.array.every(Number.isFinite)),'Non-finite scenery coordinates');
  // The ground is never drawn above the height the roads on it are given, even where it twists.
  {const e=ob.el,g=ob.terr.geometry,P=g.attributes.position,I=g.index.array;let high=0;
    for(let k=0;k<I.length;k+=3)for(const [a,b] of [[0,1],[1,2],[2,0]]){const q=[I[k+a],I[k+b]],m=f=>(f(q[0])+f(q[1]))/2;
      high=Math.max(high,m(j=>P.getY(j))-e.gH(m(j=>P.getX(j)),-m(j=>P.getZ(j))))}
    check(high<.01,'Ground above its own height by '+high)}
  // Lane lines: yellow beside the median in North America, white elsewhere.
  check(ob.flat.some(o=>o.name==='yellow road lines')===(G.lon0<-50),'Wrong colour of road lines');
  // Streets as wide as their lanes, parking and cycle lanes, and lines where those lanes are.
  {const at=(t,la,lo)=>{const sx=secStr(t,la,lo);return {cls:t.highway,w:parseFloat(sx),sx,ow:oneWay(t),ln:+t.lanes||0}},
      ny=[40.7,-73.95],ld=[51.5,-.1],kinds=(e,left)=>roadLines(e,left).L.map(l=>l[1]).join('');
    const four=at({highway:'primary',lanes:'4'},...ny),park=at({highway:'primary',lanes:'4','parking:both':'parallel'},...ny),none=at({highway:'primary',lanes:'4','parking:both':'no'},...ny);
    check(none.w>11.5&&none.w<15&&park.w-none.w>3.5&&park.w-none.w<6,'Four lanes '+[four.w,park.w,none.w]);
    check(at({highway:'residential',width:'7.5'},...ny).w===7.5&&at({highway:'residential',width:'30 ft'},...ny).w===9.1,'Mapped width not used');
    const two=roadLines(none,false),mid=two.L.filter(l=>l[1]==='c');
    check(mid.length===1&&Math.abs(mid[0][0])<.01&&two.L.filter(l=>l[1]==='d').length===2,'Four lanes lined '+kinds(none));
    check(two.F.every(o=>o<0)&&two.B.every(o=>o>0)&&roadLines(none,true).F.every(o=>o>0),'Driving on the wrong side');
    const one=at({highway:'secondary',lanes:'3',oneway:'yes','parking:both':'no'},...ld);
    check(!/c|t/.test(kinds(one,true))&&roadLines(one,true).F.length===3,'One-way street with a centre line');
    const turn=at({highway:'primary',lanes:'5','lanes:forward':'2','lanes:backward':'2','lanes:both_ways':'1','turn:lanes:forward':'left|through;right'},...ny),T=roadLines(turn,false);
    check(T.L.filter(l=>l[1]==='t').length===2&&T.s.tf==='left|through;right'&&arrowOf('through;right').join()==='through,right','Shared turning lane');
    for(const e of [four,park,none,one,turn]){const q=roadLines(e,false);check(q.L.every(l=>Math.abs(l[0])<e.w/2)&&q.s.lw>2.4&&q.s.lw<4.5,'Lanes outside their street')}
    const small=secOf(at({highway:'residential',width:'9'},...ny)),tight=secOf(at({highway:'residential',width:'6'},...ny));
    check(small.n===1&&small.pk.every(v=>v>2)&&tight.pk[0]===0&&tight.pk[1]>2,'Small streets '+JSON.stringify([small,tight]));
    // A circuit saved before this was kept has only its width: its lanes are fitted to that.
    check(roadLines({cls:'primary',w:6.8,ln:2,ow:false},false).s.lw<=3.41,'Old saved street');
    const fw=at({highway:'motorway',lanes:'3',oneway:'yes'},...ny);check(Math.abs(fwWidth(fw)-14.85)<.01,'Freeway '+fwWidth(fw));
    check(!freeway(at({highway:'trunk',lanes:'4'},...ld)),'A high street drawn as a freeway')}
  // Under an elevated road a building stays below the deck.
  {const k=[...ob.cityData.built].findIndex(b=>b.id===9999);check(k<0||ob.cityFoot.L[k].y1<8,'Building through a bridge '+(k<0?'':ob.cityFoot.L[k].y1))}
  // The ground streets close in: the strip down a divided road, the middle of a roundabout; not a city block.
  {const E=[],V=[[0,0],[200,0],[200,12],[0,12]],way=(a,b,pts,o)=>E.push({a,b,pts,w:7,ow:true,...o}),no=()=>true;
    V.forEach((v,k)=>way(k,(k+1)%4,[v,V[(k+1)%4]]));const strip=roadFaces({E},no);
    check(strip.length===1&&!strip[0].ring&&Math.abs(strip[0].A-2400)<1&&strip[0].H.length===4,'Divided road '+JSON.stringify(strip));
    E.length=0;const ring=k=>Array.from({length:7},(_,j)=>{const a=(k+j/6)*Math.PI/2;return [20*Math.cos(a),20*Math.sin(a)]});for(let k=0;k<4;k++)way(k,(k+1)%4,ring(k));way(0,9,[[20,0],[90,0]],{ow:false});
    const round=roadFaces({E},no);check(round.length===1&&round[0].ring&&round[0].H.every(h=>h[1]===1),'Roundabout '+JSON.stringify(round));
    E.length=0;const B=[[0,0],[90,0],[90,80],[0,80]];B.forEach((v,k)=>way(k,(k+1)%4,[v,B[(k+1)%4]]));check(!roadFaces({E},no).length,'A city block taken for an island')}
  // A freeway out beyond the circuit, its two directions mapped 12 m apart, with an exit: signs over the road with the map's words, stripes where the
  // ramp parts from it, light poles, and a barrier between the two directions. Nothing of it stands by the track.
  {let top=-1e9,mx=0;for(const q of r.S){if(q[1]>top){top=q[1];mx=q[0]}}const Y=top+110,ll=(x,y)=>{const [lat,lon]=G.toLL([mx+x,Y+y]);return {lat,lon}},line=(...P)=>P.map(q=>ll(...q)),
      W=(id,tags,geometry,nodes)=>({type:'way',id,tags,geometry,nodes}),m={highway:'motorway',lanes:'4',oneway:'yes'};
    const hw2=hwEls({elements:[W(9101,{...m,ref:'I 5'},line([-320,0],[0,0]),[1,2]),W(9102,{...m,ref:'I 5',destination:'Northport'},line([0,0],[320,0]),[2,3]),W(9103,{...m,ref:'I 5'},line([320,12],[-320,12]),[4,5]),
      W(9104,{highway:'motorway_link',lanes:'1',oneway:'yes','junction:ref':'12',destination:'Testville'},line([0,0],[40,-4],[80,-9],[130,-19],[200,-40]),[2,6])]});
    for(const o of ob.flat)ob.scene.remove(o);ob.flat=[];drawStreets(r,hw2,true);
    const mesh=n=>ob.flat.find(o=>o.name===n),pos=n=>mesh(n).geometry.attributes.position.array,away=(x,y)=>Math.min(...r.S.map(q=>Math.hypot(q[0]-x,q[1]-y)));
    check(ob.fwSigns.some(t=>t.no.endsWith('12')&&t.d.includes('Testville'))&&ob.fwSigns.some(t=>t.d.includes('Northport')),'Signs '+JSON.stringify(ob.fwSigns));
    const sg=pos('freeway signs');for(let k=0;k<sg.length;k+=3)check(sg[k+1]>tH(sg[k],-sg[k+2])+5.5&&away(sg[k],-sg[k+2])>20,'Sign too low or by the track');
    check(ob.gores.length>0,'No stripes at the exit');
    const L=mesh('freeway lamps');check(L?.count>4,'No freeway lamps');for(let k=0;k<L.count;k++){const a=L.instanceMatrix.array;check(away(a[k*16+12],-a[k*16+14])>20,'Freeway lamp by the track')}
    const w=pos('bridge deck and barriers');let mid=0;for(let k=0;k<w.length;k+=3){const x=w[k]-mx,y=-w[k+2]-Y;if(Math.abs(x)<250&&y>-1&&y<13&&w[k+1]>tH(w[k],-w[k+2])+.9)mid++}check(mid>40,'No barrier between the two directions '+mid)}
  // Two walls in one place flicker: a block hidden in a bigger one goes, one that
  // rises out of it starts from its roof, and the skyline leaves out what the city has drawn.
  const box=(x,y,w,y0,y1)=>({v:[[x,y],[x+w,y],[x+w,y+w],[x,y+w]],A:w*w,y0,y1});
  const [podium,hidden,tower,apart]=[box(0,0,40,0,12),box(4,4,10,0,9),box(20,0,20,0,90),box(200,0,20,0,30)];
  bodyStack([podium,hidden,tower,apart]);
  check(hidden.drop&&!podium.drop&&tower.y0===12&&tower.on===podium&&apart.y0===0,'Blocks drawn through each other');
  // The soft shade where things meet the ground: dark at the foot of a building near the track, clear out on the road.
  {const F=footU().u,cv=FM.cv,b=F.fmB.value,cx=cv.getContext('2d');
    const at=(x,y)=>cx.getImageData(Math.floor((x-b.x)/b.z*cv.width),Math.floor((1-(y-b.y)/b.w)*cv.height),1,1).data[0];
    check(F.fmK.value===1&&F.fmT.value.image===cv,'No shade where the city meets the ground');
    const near=ob.cityFoot.L.filter(q=>q.y0<=tH(...q.v[0])&&q.v[0][0]>b.x+30&&q.v[0][1]>b.y+30&&q.v[0][0]<b.x+b.z-30&&q.v[0][1]<b.y+b.w-30);
    check(near.length&&near.every(q=>at(...q.v[0])<215),'Building without shade at its foot');
    const road=[];for(let i=0;i<r.N;i+=16){const p=obPos(r,i,0);road.push(at(p.x,-p.z))}
    check(road.filter(v=>v>235).length>road.length*.8,'Shade over the road '+road.join());
    // Paving is for towns; its picture averages a middling grey, so it fades out evenly far off.
    check(ob.gU.gP.value.z===1,'No paving in a town');
    const px=paveTex().image.data;for(const c of [0,1,2]){let m=0;for(let k=c;k<px.length;k+=4)m+=px[k];check(Math.abs(m/(px.length/4)-128)<4,'Uneven paving picture '+c)}}
  const wide=ob.wideFar,city=ob.cityFoot;
  check(city?.sc===ob.scene&&city.L.length>0,'No record of the city for the skyline to give way to');
  const drawn=city.L.find(q=>q.y0===0),I=new THREE.BufferAttribute(Uint32Array.from({length:12},(_,k)=>k),1);
  const twin={v:drawn.v,y0:0,y1:60,r:[[{g:{index:I}},0,6]]},other={v:drawn.v.map(([x,y])=>[x+9000,y]),y0:0,y1:60,r:[[{g:{index:I}},6,12]]};
  ob.wideFar={sc:ob.scene,L:[bodyBox(twin),bodyBox(other)]};wideYield();
  check(twin.hid&&!other.hid&&I.array.join()==='0,0,0,0,0,0,6,7,8,9,10,11','Skyline building drawn over the city');
  ob.cityFoot={sc:ob.scene,L:[]};wideYield();
  check(I.array.every((v,k)=>v===k),'Skyline building not put back');
  ob.wideFar=wide;ob.cityFoot=city;
  const wet=standIns(r,{elements:[],temporary:true},()=>true,()=>1);
  check(!wet.avenue.length&&!wet.b.length&&!wet.t.length&&!wet.lawn.length,'Placed buildings or street furniture in water');
  return {kind:look.kind,temporary:stats.buildings,mapped:ob.cityStats.buildings,pavements:ob.pave.size,pub:window.pubN}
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
