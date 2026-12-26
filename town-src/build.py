import re,shutil,pathlib,os
LIVE=bool(os.environ.get('LIVE'))      # LIVE=1 writes the pages for whatsgusupto.com into public/ as town.html and town-*.html
S=pathlib.Path('/home/claude/gus/public'); O=pathlib.Path('/tmp/townlive' if LIVE else '/home/claude/walk/out'); O.mkdir(exist_ok=True); J=open('/home/claude/walk/city.js').read()
GUARD="""<script>(()=>{const arr=(k,d)=>{try{const v=localStorage.getItem(k);if(v===null)return;let a;try{a=JSON.parse(v)}catch(e){}if(!Array.isArray(a))localStorage.setItem(k,d)}catch(e){}};arr('gus-cross-owned','["everyday"]');arr('gus-fly-gear-owned','["red"]');arr('gus-acc-owned','[]')})()</script>\n"""
def rep(s,a,b,n=1):
    assert s.count(a)>=1,a[:60]; return s.replace(a,b)
BR='<script>\n'+open('/home/claude/walk/bridge.js').read()+'</script>\n'
def src(f): return re.sub(r'<script id="townOffer">.*?</script>\n?','',(S/f).read_text(),flags=re.S)      # the live pages' own way into town stays out of the town
fly=src('fly.html'); gi=fly.index("    const GEAR = {"); gj=fly.index("    function gusWithGear(",gi)
WJ=open('/home/claude/walk/wear.js').read(); GJ="const {GEAR, gearDraw} = (() => { const INK = '#161b2b';\n"+fly[gi:gj]+"return { GEAR, gearDraw }; })();\n"
def wear(s,extra=''): k=s.rindex('</body>'); return s[:k]+'<script>\n'+WJ+extra+'</script>\n'+s[k:]
def spend(s,f):   # the prize machine line on the end card becomes a pointer to the shops
    n=0
    def one(m):
        nonlocal n; n+=1; return '<p style="font-size:14px;opacity:.75">\\u{1F355} ${G.coins} to spend in town</p>'
    s=re.sub(r"\$\{G\.coins >= PRICE && (?:[^`]|`<(?:[^`$]|\$\{[^`{}]*\})*`)*?: `(?:[^`$]|\$\{[^`{}]*\})*`\}",one,s); assert n>=1,(f,n); return s
def br(s): k=s.index('</head>'); return s[:k]+GUARD+BR+s[k:]
def off(s):   # the preview has no server: no saved boards, fonts beside the page
    if LIVE: return s
    i=s.index('const API = {'); j=s.index('\n};',i)+3
    s=s[:i]+s[j:]; return s.replace('url(/','url(').replace('href="/bg-','href="bg-').replace('href="/is-','href="is-').replace('href="/favicon','href="favicon')
idx=src('index.html')
city=off(idx)
city=re.sub(r'<title>.*?</title>','<title>Gus’s City</title>\n<meta name="claude:search" content="A playable town map at dusk. You walk a cartoon man called Gus around a snowy city, and each landmark opens one of ten small arcade games and eight shops can be entered: a puzzle in his apartment, a building site, a pizzeria, a bus stop, a moving van and more. Playing a game turns its lights on. A hub world or overworld map for a browser arcade.">',city,count=1)
city=re.sub(r'<link rel="canonical"[^>]*>\n?|<meta property="og:[^>]*>\n?|<meta name="twitter:[^>]*>\n?','',city)
city=rep(city,'</head>\n<body>','<script>window.ARCADE_PAGE = 1; window.CITY_FRAME = 1;'+('window.CITY_LIVE = 1' if LIVE else '')+'</script><style>body>*:not(#wRoot):not(#keyDrop){display:none!important}</style>\n</head>\n<body>')
city=rep(city,'return { show, cities,','return { show, art, cities,')
k=city.rindex('</script>'); city=city[:k]+'</script>\n<script>\n'+J+city[k:]
(O/'index.html').write_text(wear(city,GJ).replace('</head>',GUARD+'</head>',1))
a=off(idx); a=rep(a,"const P = location.pathname, tr","const P = location.hash.replace('#', '/'), tr"); a=rep(a,"nk = d2 < 3","nk = window.CITY_GAME ? null : d2 < 3"); (O/'apartment.html').write_text(br(a))
for f in ['build','cross','fly','pack','pizza','pop','run','hoops','coaster','race']: 
    g=spend(off(src(f+'.html')),f) if f!='race' else off(src(f+'.html'))
    if f=='run': g=rep(g,"      if (G.magnet > G.t) { c.globalAlpha","      try { WEAR.back(c); } catch (e) {}\n      if (G.magnet > G.t) { c.globalAlpha")
    if f=='run':
        g=rep(g,"const n = it.gold ? 2 : 1; G.coins += n;","G.pick = (G.pick | 0) + (it.gold ? 2 : 1); const n = G.pick >> 3; G.pick &= 7; G.coins += n;"); g=rep(g,"if (it.gold) pop('+2","if (n) pop('+1"); g=rep(g,"metres \\u00B7 \\u{1F355} ' + G.coins","meters \\u00B7 \\u{1F355} ' + (G.pick | 0) + '/8'"); g=g.replace('<p class="sub">metres','<p class="sub">meters')
        g=rep(g,"G.runCoins = 0","G.pick = 0, G.runCoins = 0") if 'G.runCoins = 0' in g else g
    if f=='build': g=rep(g,"typeof API !== 'undefined' ? '/build' : location.href.replace('#daily', '')","location.href.replace('#daily', '')")
    if f=='pizza': g=rep(g,"I made a ${T[G.biggest].name.toLowerCase()}","My biggest was ${T[G.biggest].name.toLowerCase()}")
    (O/(f+'.html')).write_text(wear(br(g)))
for f in S.glob('*.woff2'): shutil.copy(f,O)
shutil.copy(S/'favicon.svg',O)

q=(O/'pop.html').read_text(); assert q.count("G.best, 14, ty - 46)")==2; (O/'pop.html').write_text(q.replace('G.best, 14, ty - 46)','G.best, 14, ty - 12)'))

for f in ['hoops','pop']:
    q=(O/(f+'.html')).read_text(); assert q.count("cw - 14, ty - 42)") in (0,1,2); q=q.replace("cw - 14, ty - 42)","cw - 14, ty - 8)")
    if f=='hoops': assert q.count("G.best, 14, ty - 46)")==2; q=q.replace("G.best, 14, ty - 46)","G.best, 14, ty - 12)")
    (O/(f+'.html')).write_text(q)
q=(O/'build.html').read_text(); assert "fillText(n + ' floors', PW" in q; (O/'build.html').write_text(q.replace("fillText(n + ' floors', PW","fillText(n + (n === 1 ? ' floor' : ' floors'), PW"))
q=(O/'pizza.html').read_text(); (O/'pizza.html').write_text(q.replace("My biggest was ${","My biggest: ${"))
for h in O.glob('*.html'): h.write_text(re.sub(r'\b(same|its|New) colour',r'\1 color',h.read_text()))

if LIVE:
    HEAD="""<link rel="canonical" href="https://whatsgusupto.com/town">
<meta name="description" content="Walk Gus around town, play 11 free games and spend the pizza slices you win. New puzzles every day. No download, no sign-up.">
<meta property="og:title" content="What's Gus Up To?">
<meta property="og:description" content="Walk Gus around town, play 11 free games and spend the pizza slices you win. No download, no sign-up.">
<meta property="og:url" content="https://whatsgusupto.com/town">
<meta property="og:type" content="website">
<meta property="og:site_name" content="What's Gus Up To?">
<meta property="og:image" content="https://whatsgusupto.com/gus-arcade.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="https://whatsgusupto.com/gus-arcade.jpg">
<script>if(/^#vs-/.test(location.hash))location.replace('/games'+location.hash)</script>
"""
    G=['apartment','build','cross','fly','pack','pizza','pop','run','hoops','coaster','race']
    for h in ['index']+G:
        t=(O/(h+'.html')).read_text()
        if h=='index':
            t=re.sub(r'<meta name="claude:search"[^>]*>\n?|<meta name="description"[^>]*>\n?','',t).replace('</title>','</title>\n'+HEAD,1).replace('<title>Gus’s City</title>','<title>What\'s Gus Up To?</title>')
            for q in G: t=t.replace("file: '"+q+".html","file: 'town-"+q+".html")
            assert t.count("file: 'town-")>=12,t.count("file: 'town-")
        else: t=re.sub(r'<link rel="canonical"[^>]*>\n?|<meta property="og:[^>]*>\n?|<meta name="twitter:[^>]*>\n?','',t).replace('</title>','</title>\n<meta name="robots" content="noindex">',1)
        (S/('town.html' if h=='index' else 'town-'+h+'.html')).write_text(t)
