# makes fake.html from the hoops page's shell (Gus, fonts) + core.js + client.js. LIVE=1 writes the website's page, otherwise the private test copy.
import re,os,pathlib,shutil
S=pathlib.Path('/home/claude/gus/public'); H=pathlib.Path('/home/claude/fake'); LIVE=bool(os.environ.get('LIVE'))
s=(S/'hoops.html').read_text(); k=s.index('/* ================= GUS SHOOTS HOOPS'); k=s.rindex('<script>',0,k); s=s[:k]
D="One of you is spotting. Everyone else is hiding as Gus. A quick party game for 2 to 8 friends, free, no download."
s=s.replace('Gus Shoots Hoops','Fake Gus').replace('Swipe to shoot hoops with Gus on a rooftop court. Free, no download.',D).replace('whatsgusupto.com/hoops','whatsgusupto.com/fake')
s=s.replace(':not(#keyDrop)',':not(#gRoot)'); assert ':not(#gRoot)' in s
s=re.sub(r'<meta name="claude:search"[^>]*>\n?','',s)
if not LIVE:
    i=s.index('const API = {'); j=s.index('\n};',i)+3; s=s[:i]+s[j:]; s=s.replace('url(/','url(').replace('href="/bg-','href="bg-').replace('href="/is-','href="is-').replace('href="/favicon','href="favicon')
    s=re.sub(r'<link rel="canonical"[^>]*>\n?|<meta property="og:[^>]*>\n?|<meta name="twitter:[^>]*>\n?','',s)
s+='<script>window.FAKE_ONLINE = '+('1' if LIVE else '0')+'</script>\n<script>\n'+(H/'core.js').read_text()+'</script>\n<script>\n'+(H/'client.js').read_text()+'</script>\n</body>\n</html>\n'
if LIVE: (S/'fake.html').write_text(s.replace('</title>','</title>\n<meta name="robots" content="noindex">',1))      # drop noindex once it is linked from the site
else:
    O=H/'out'; O.mkdir(exist_ok=True); (O/'index.html').write_text(s)
    for f in S.glob('*.woff2'): shutil.copy(f,O/f.name)
    shutil.copy(S/'favicon.svg',O/'favicon.svg')
