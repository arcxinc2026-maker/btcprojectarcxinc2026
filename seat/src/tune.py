# plays a game and listens to what comes out of the speaker: right track, silent on stop, silent on a fake-out, back afterwards, mute, tab away
from playwright.sync_api import sync_playwright
import sys
TAP="""()=>{const N=AudioNode.prototype.connect;window.__an=null;AudioNode.prototype.connect=function(d,...a){if(d instanceof AudioDestinationNode){if(!window.__an||window.__an.context!==this.context){window.__an=this.context.createAnalyser();__an.fftSize=2048;N.call(__an,d)}return N.call(this,__an)}return N.call(this,d,...a)};window.__lv=()=>{if(!__an)return 0;const b=new Float32Array(2048);__an.getFloatTimeDomainData(b);return Math.sqrt(b.reduce((q,v)=>q+v*v,0)/2048)}}"""
with sync_playwright() as p:
    b=p.chromium.launch(args=['--autoplay-policy=user-gesture-required'])
    for url in sys.argv[1:]:
        x=b.new_context(viewport={'width':390,'height':740},has_touch=True,is_mobile=True); x.add_init_script("("+TAP+")()"); g=x.new_page(); e=[]; g.on('pageerror',lambda q:e.append(str(q)[:200])); g.goto(url); g.wait_for_timeout(1200); g.locator('#lPlay').tap(); print(url)
        g.evaluate("""()=>{window.__L=[];let ph='',t0=0,seen=0;setInterval(()=>{const G=LSG.G,T=performance.now()/1000;if(G.phase!==ph){ph=G.phase;t0=T}__L.push([ph,G.rd?G.rd.n:0,+(T-t0).toFixed(3),+__lv().toFixed(4),+(T-G.dip).toFixed(2),LSG.tune?LSG.tune.n:0])},20)}""")
        for r in range(5):
            g.wait_for_function("LSG.G.phase==='grab'",timeout=40000)
            for k in range(8):
                q=g.evaluate("()=>{const G=LSG.G,m=G.m[G.room.you];if(G.phase!=='grab'||!m||m.sat!==undefined)return null;const f=G.rd.open.filter(i=>G.sat[i]===undefined).map(i=>[SEAT.dist([m.x,m.y],SEAT.spot(i)),i]).sort((a,b)=>a[0]-b[0])[0];if(!f)return null;const v=LSG.view(),s=SEAT.spot(f[1]);return [s[0]*v.Z+v.ox,(s[1]-20)*v.Z+v.oy]}")
                if q: g.touchscreen.tap(*q)
                g.wait_for_timeout(250)
            g.wait_for_function("LSG.G.phase==='music'||LSG.G.phase==='final'",timeout=20000)
            if g.evaluate("LSG.G.phase")=='final': break
        g.wait_for_timeout(900); L=g.evaluate("__L"); 
        for n in range(1,8):
            M=[q for q in L if q[0]=='music' and q[1]==n]; 
            if not M: continue
            on=next((q[2] for q in M if q[3]>.02),None); body=[q[3] for q in M if q[2]>.6 and q[4]>.7]; dip=[q[3] for q in M if .08<q[4]<.25]; st=[q[3] for q in L if q[0]=='grab' and q[1]==n and .22<q[2]<.3]
            print(f"  round {n} track {M[-1][5]} first sound {on}s level {sum(body)/max(1,len(body)):.3f} quiet moments {sum(v<.004 for v in body)} | after stop {max(st or [0]):.4f} | fake-out {(max(dip) if dip else 'none')}")
        print('  finale level',max([q[3] for q in L if q[0]=='final'] or [0]),'place',g.evaluate("LSG.G.final&&LSG.G.final.rank.findIndex(q=>q.id===LSG.G.room.you)+1"))
        g.evaluate("LSG.solo()"); g.wait_for_function("LSG.G.phase==='music'"); g.wait_for_timeout(700); a=g.evaluate("__lv()"); g.locator('#lSnd').tap(); g.wait_for_timeout(300); m=g.evaluate("__lv()"); g.locator('#lSnd').tap(); g.wait_for_timeout(500); print('  mute',round(a,3),round(m,4),'back',round(g.evaluate("__lv()"),3),'errors',len(e),e[:2]); x.close()
    b.close()
