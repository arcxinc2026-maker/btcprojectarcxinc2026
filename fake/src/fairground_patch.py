# Puts Fake Gus in the fairground. usage: python3 fairground_patch.py <in> <out>   (works on the built town page; the same edits apply to index.html's HOMEPG.art and town-src/city.js)
import sys
s=open(sys.argv[1]).read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:90]); s=s.replace(a,b)
# the picture on the button
r("    } else if (kind === 'race') {","""    } else if (kind === 'fake') {                   // three of the same man, and a question
      c.fillStyle = '#d9cbb0'; c.fillRect(0, 0, S, S); c.fillStyle = '#7fa9b8'; c.fillRect(0, 0, S, S * 0.36); c.strokeStyle = '#252A29'; c.lineWidth = 2; c.beginPath(); c.moveTo(0, S * 0.36); c.lineTo(S, S * 0.36); c.stroke();
      for (const [x, fl] of [[14, 0], [36, 1], [58, 0]]) { c.save(); c.translate(x, 67); c.scale(0.62, 0.62); gus(c, 0, 0, 'stand', { fit: 'breton', flip: !!fl }); c.restore(); }
      c.fillStyle = '#e5484d'; c.strokeStyle = '#252A29'; c.lineWidth = 2; c.beginPath(); c.arc(36, 12, 8.5, 0, TAU); c.fill(); c.stroke(); c.fillStyle = '#fff'; c.font = '800 13px sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText('?', 36, 12.5);
    } else if (kind === 'race') {""")
# the place, its door, and the ground it stands on
r("door: [520, 2088], hit: [220, 2040, 600, 330], pin: [520, 1938] }];","""door: [520, 2088], hit: [220, 2040, 600, 330], pin: [520, 1938] },
      { id: 'fake', lab: 'Fake Gus', col: '#8e5bc0', at: 'the Fake Gus tent', name: 'Fake Gus', sub: 'LIVE \\u00B7 hide among the Guses, 2 to 8 friends', url: '/fake', file: 'fake.html', key: ['fake'], door: [1290, 2422], hit: [1190, 2236, 200, 170], pin: [1290, 2222], mp: [1330, 1985] }];""")
r("'coaster', 'race'].map(byId)","'coaster', 'race', 'fake'].map(byId)")
r("[1290, 2390, 44]","[1290, 2364, 46]")
r("[[960, 2350, 'HOOPS ARENA', 'COMING SOON'], [1290, 2390, 'MORE LIVE GAMES', 'COMING SOON']]","[[960, 2350, 'HOOPS ARENA', 'COMING SOON']]")
r("    function arch(g, lit, k) {","""    function fakeTent(g, lit) {      // a purple tent full of the same man
      if (lit) glow(g, 0, -60, 110, WARM, 0.8); poly(g, [[-74, 0], [74, 0], [74, -72], [0, -126], [-74, -72]], '#f6efe0'); for (let i = 0; i < 4; i++) poly(g, [[-74 + i * 37, 0], [-55 + i * 37, 0], [-55 + i * 37, -72 - Math.min(i, 3 - i) * 12], [-74 + i * 37, -72 - Math.min(i, 3 - i) * 12]], '#8e5bc0');
      poly(g, [[-22, 0], [22, 0], [0, -50]], lit ? '#ffd98a' : INK); box(g, -70, -82, 140, 27, '#2b3a55', 6, 3); word(g, 'FAKE GUS', -16, -68, 16, YEL, 96); box(g, 36, -77, 30, 17, '#e5484d', 5, 2); word(g, 'LIVE', 51, -68, 9.5, '#fff');
      for (const [x, y, f] of [[-92, 14, 0], [-62, 24, 1], [62, 24, 0], [92, 14, 1]]) { oval(g, x, y, 13, 4, 'rgba(22,27,43,.25)', 0); g.save(); g.translate(x, y); g.scale(0.74, 0.74); const k = CUR_SANTA; CUR_SANTA = false; gus(g, 0, 0, 'stand', { fit: 'breton', flip: !!f, acc: {} }); CUR_SANTA = k; g.restore(); }
      disc(g, 62, -44, 11, '#e5484d', 2.5); word(g, '?', 62, -43.5, 15, '#fff');
    }
    function arch(g, lit, k) {""")
r("    STAT.push({ x: 520, y: 2078,","    STAT.push({ x: 1290, y: 2366, h: 150, d: g => stamp(g, 'fake' + isLit('fake'), 1290, 2366, 112, 132, 30, q => fakeTent(q, isLit('fake'))) }, { x: 520, y: 2078,")
open(sys.argv[2],'w').write(s)
