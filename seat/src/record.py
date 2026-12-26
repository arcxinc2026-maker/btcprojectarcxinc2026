# Records Last Seat's music: renders each part of music.js in a browser, balances them by ear-weighted loudness, masters for phone speakers, writes audio/*.mp3
from playwright.sync_api import sync_playwright
import numpy as np, base64, wave, subprocess, pathlib
H=pathlib.Path(__file__).resolve().parent; A=H/'audio'; A.mkdir(exist_ok=True); SR=44100; PAD=int(.12*SR)
WANT={'drum':0,'lead':-1.5,'horn':-3.5,'bass':-3.5,'clav':-9,'keys':-7.5,'hat':-9,'perc':-12}      # dB beside the drums
def aw(f):
    f=np.maximum(f,1.); q=f*f; return (12194**2*q*q)/((q+20.6**2)*np.sqrt((q+107.7**2)*(q+737.9**2))*(q+12194**2))*1.2589
def loud(m):
    F=np.abs(np.fft.rfft(m)*aw(np.fft.rfftfreq(len(m),1/SR)))**2; return 10*np.log10(F.sum()*2/len(m)**2+1e-12)
def bands(m):
    F=np.abs(np.fft.rfft(m))**2; q=np.fft.rfftfreq(len(m),1/SR); return ' '.join(f"{n} {10*np.log10(F[(q>=l)&(q<h)].sum()/F.sum()):.0f}" for n,l,h in(('<150',0,150),('150-500',150,500),('0.5-2k',500,2000),('2-6k',2000,6000),('>6k',6000,20000)))
def save(p,a):
    w=wave.open(str(p),'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(a,-1,1)*32767).astype('<i2').tobytes()); w.close()
with sync_playwright() as p:
    b=p.chromium.launch(); g=b.new_page(); g.goto('about:blank'); g.add_script_tag(content=(H/'music.js').read_text())
    for n in (1,2,3,4,5,0):
        mix=None; note=[]
        for k,want in WANT.items():
            r=g.evaluate("""async([n,k,sr])=>{const [l,r,N]=await SEATBAND.part(n,k,sr),i=new Float32Array(l.length*2);for(let q=0;q<l.length;q++){i[2*q]=l[q];i[2*q+1]=r[q]}const u=new Uint8Array(i.buffer);let s='';for(let q=0;q<u.length;q+=32768)s+=String.fromCharCode.apply(null,u.subarray(q,q+32768));return [N,btoa(s)]}""",[n,k,SR])
            a=np.frombuffer(base64.b64decode(r[1]),dtype=np.float32).reshape(-1,2).astype(float).copy(); N=r[0]
            if n: t=a[N:].copy(); a=a[:N]; a[:len(t)]+=t
            L=loud(a.mean(1))
            if L<-90: continue
            a*=10**((want-24-L)/20); note.append(k); mix=a if mix is None else mix+a
        if n: mix=np.concatenate([mix,mix,mix])                       # so the compressor is already breathing when the loop comes round
        save(A/'t.wav',mix/max(1,np.abs(mix).max()))
        subprocess.run(['ffmpeg','-y','-v','error','-i',A/'t.wav','-af','highpass=f=55,equalizer=f=110:t=q:w=0.9:g=-2,equalizer=f=1800:t=q:w=0.8:g=2,acompressor=threshold=-20dB:ratio=2.5:attack=12:release=120:makeup=1.6,loudnorm=I=-15:TP=-2:LRA=7,aresample=44100,alimiter=limit=0.84:level=0',A/'m.wav'],check=True)
        w=wave.open(str(A/'m.wav')); ch=w.getsampwidth(); m=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').reshape(-1,2)/32768
        if n: m=m[N-PAD:2*N+PAD]; j=np.abs(m[PAD]-m[PAD+N]).max()      # a little of the loop on both sides: the join falls inside real music
        else: j=0; m=m*np.minimum(1,np.linspace(8,0,len(m)))[:,None]
        save(A/'m.wav',m); f=A/f'seat-{n}.mp3'; subprocess.run(['ffmpeg','-y','-v','error','-i',A/'m.wav','-c:a','libmp3lame','-b:a','80k','-ar','44100',f],check=True)
        print(f"stop {n}: {N/SR:.3f}s {f.stat().st_size//1024}KB peak {np.abs(m).max():.2f} loud(A) {loud(m.mean(1)):.1f} | {bands(m.mean(1))} | join {j:.3f} | {' '.join(note)}",flush=True)
    b.close()
for x in('t.wav','m.wav'): (A/x).unlink()
