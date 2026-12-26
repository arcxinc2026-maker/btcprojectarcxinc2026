# makes seat.html from the hoops page's shell (Gus, fonts) + core.js + client.js. LIVE=1 writes the website's page, otherwise the private test copy.
import re,os,pathlib,shutil
S=pathlib.Path('/home/claude/gus/public'); H=pathlib.Path('/home/claude/seat'); LIVE=bool(os.environ.get('LIVE'))
s=(S/'hoops.html').read_text(); k=s.index('/* ================= GUS SHOOTS HOOPS'); k=s.rindex('<script>',0,k); s=s[:k]
D="Musical chairs on the subway. When the music stops, grab a seat. Play live, free, no download."
s=s.replace('Gus Shoots Hoops','Last Seat').replace('Swipe to shoot hoops with Gus on a rooftop court. Free, no download.',D).replace('whatsgusupto.com/hoops','whatsgusupto.com/seat')
s=s.replace(':not(#keyDrop)',':not(#lRoot)'); assert ':not(#lRoot)' in s
s=re.sub(r'<meta name="claude:search"[^>]*>\n?','',s)
if not LIVE:
    i=s.index('const API = {'); j=s.index('\n};',i)+3; s=s[:i]+s[j:]; s=s.replace('url(/','url(').replace('href="/bg-','href="bg-').replace('href="/is-','href="is-').replace('href="/favicon','href="favicon')
    s=re.sub(r'<link rel="canonical"[^>]*>\n?|<meta property="og:[^>]*>\n?|<meta name="twitter:[^>]*>\n?','',s)
import base64
MUS='' if LIVE else '; window.SEAT_AUDIO = ['+','.join('"'+base64.b64encode((H/f'audio/seat-{n}.mp3').read_bytes()).decode()+'"' for n in range(6))+']'
s+='<script>window.SEAT_ONLINE = '+('1' if LIVE else '0')+MUS+'</script>\n<script>\n'+(H/'core.js').read_text()+'</script>\n<script>\n'+(H/'client.js').read_text()+'</script>\n</body>\n</html>\n'
if LIVE:
    for n in range(6): shutil.copy(H/f'audio/seat-{n}.mp3',S/f'seat-{n}.mp3')
    (S/'seat.html').write_text(s.replace('</title>','</title>\n<meta name="robots" content="noindex">',1))      # drop noindex once it is linked from the site
else:
    O=H/'out'; O.mkdir(exist_ok=True); (O/'index.html').write_text(s)
    for f in S.glob('*.woff2'): shutil.copy(f,O/f.name)
    shutil.copy(S/'favicon.svg',O/'favicon.svg')
