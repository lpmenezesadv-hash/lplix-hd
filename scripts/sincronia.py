"""Motor de sincronia: compara a voz do áudio com os tempos da legenda. Copiado do lote de 345 filmes de 29/12/2026.

corrige(legendas, voz, alcance) -> (legendas novas, medidas). Testa deslocamento fixo, linear, por trechos e troca de fps.
Regras que custaram erro: o áudio precisa ser lido respeitando os tempos do vídeo (aresample async), senão a medida sai torta;
em .avi e .rmvb a leitura por saltos engana, então ali só vale o áudio inteiro; toda correção é auditada por um segundo método.
"""
import numpy as np
from comum import *
F = 512 / 16000
VOZ = AQUI / 'voz'
TS=re.compile(r"(\d+):(\d+):(\d+)[,.:](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.:](\d+)")
def parse(t,fps=23.976):
    t=t.replace("\r\n","\n").replace("\r","\n"); o=[]
    D=re.findall(r"(?m)^Dialogue:[^,]*,(\d+):(\d+):(\d+)\.(\d+),(\d+):(\d+):(\d+)\.(\d+),(?:[^,]*,){6}(.*)$",t)
    if D:  # .ass e .ssa
        for d in D:
            g=[int(x) for x in d[:8]]; o.append([g[0]*3600+g[1]*60+g[2]+g[3]/100,g[4]*3600+g[5]*60+g[6]+g[7]/100,re.sub(r"\{[^}]*\}","",d[8]).replace("\\N","\n").replace("\\n","\n").strip()])
        return sorted(c for c in o if c[2])
    if not TS.search(t):
        for l in t.split("\n"):
            m=re.match(r"\{(\d+)\}\{(\d+)\}(.*)",l)
            if m and int(m[1])>1: o.append([int(m[1])/fps,int(m[2])/fps,re.sub(r"\{[^}]*\}","",m[3]).replace("|","\n").strip()])
        return o
    P=[]; L=t.split("\n")
    for i,l in enumerate(L):
        m=TS.search(l)
        if m:
            g=[int(x) for x in m.groups()]; ms=lambda x,s:x/10**len(s)
            P.append((i,g[0]*3600+g[1]*60+g[2]+ms(g[3],m[4]),g[4]*3600+g[5]*60+g[6]+ms(g[7],m[8])))
    for n,(i,a,b) in enumerate(P):
        e=P[n+1][0] if n+1<len(P) else len(L); x=L[i+1:e]
        while x and not x[-1].strip(): x.pop()
        if n+1<len(P) and x and x[-1].strip().isdigit(): x.pop()
        while x and not x[-1].strip(): x.pop()
        o.append([a,b,"\n".join(y for y in x if y.strip())])
    return [c for c in o if c[2]]
def voz(v, so_cache=False):
    """Probabilidade de fala a cada 32 ms, no áudio inteiro. Fica guardada; mudar o arquivo de pasta não perde."""
    f = VOZ / (chave_audio(v) + '.npy')
    if f.exists():
        return np.load(f)
    if so_cache:
        return None
    from faster_whisper.vad import get_vad_model
    VOZ.mkdir(exist_ok=True)
    m, r, n = get_vad_model(), [], 512 * 9375
    p = subprocess.Popen(['ffmpeg', '-v', 'quiet', '-i', str(v), '-map', '0:a:0', '-af', 'aresample=async=1:first_pts=0', '-ac', '1', '-ar', '16000',
                          '-f', 's16le', '-'], stdout=subprocess.PIPE)
    while b := p.stdout.read(n * 2):
        a = np.frombuffer(b[:len(b) // 2 * 2], np.int16).astype(np.float32) / 32768
        r.append(np.ravel(m(np.pad(a, (0, (-len(a)) % 512)))))
    x = np.concatenate(r).astype(np.float16) if r else np.zeros(0, np.float16)
    fim = p.wait()
    vivo()
    if fim == 0 and len(x) * F > .9 * sonda(v)['segundos']:  # leitura cortada não vira medida guardada
        np.save(f, x)
    return x


def mask(c,n,k=1,o=0):
    m=np.zeros(n,np.float32)
    for a,b,_ in c:
        i=int((a*k+o)/F); j=int((min(b,a+6)*k+o)/F)
        if j>0 and i<n: m[max(i,0):j]=1
    return m
def xc(s,m,R):
    n=len(s); L=1<<int(np.ceil(np.log2(2*n))); s=s-s.mean(); m=m-m.mean()
    c=np.fft.irfft(np.fft.rfft(s,L)*np.conj(np.fft.rfft(m,L)),L); r=int(R/F); c=np.concatenate([c[-r:],c[:r+1]])/(np.linalg.norm(s)*np.linalg.norm(m)+1e-9); return c,(np.arange(-r,r+1))*F
K={"1":1,"25>23.976":25/23.976,"23.976>25":23.976/25,"24>23.976":24/23.976,"23.976>24":23.976/24,"25>24":25/24,"24>25":24/25,"29.97>23.976":29.97/23.976,"23.976>29.97":23.976/29.97,"25>29.97":25/29.97,"29.97>25":29.97/25}
def onset(c,s):
    d=(s>.5).astype(int); on=np.flatnonzero(np.diff(d)==1); keep=[i for i in on if d[max(0,i-9):i+1].sum()==0]; return np.array(keep)*F
def fine(A,O,R=1.2,w=.15):
    d=np.sort((O[None]-A[:,None]).ravel()); d=d[abs(d)<R]
    if len(d)<6: return 0,0,0
    c=np.searchsorted(d,d+2*w)-np.arange(len(d)); i=c.argmax(); return float(np.median(d[i:i+c[i]])),int(c[i]),len(d)*2*w/(2*R)
def measure(c,p,R=150):
    s=(p>.5).astype(np.float32); n=len(s); res=[]
    for k,v in K.items():
        x,l=xc(s,mask(c,n,v),R); i=x.argmax(); res.append((float(x[i]),k,float(l[i])))
    res.sort(reverse=True); sc,k,o=res[0]; kv=K[k]; O=onset(None,p); W=[]
    st=int(480/F)
    M=mask(c,n,kv,o)
    for a in range(0,n,st//2):
        z=slice(a,min(n,a+st))
        if z.stop-a<st//3 or M[z].mean()<.04: continue
        x,l=xc(s[z],M[z],12); i=x.argmax(); far=np.abs(l-l[i])>2; q=float(x[i]/(x[far].std()+1e-6)); t=(a+z.stop)/2*F
        A=np.array([y[0]*kv+o+l[i] for y in c]); A=A[(A>a*F)&(A<z.stop*F)]; OO=O[(O>a*F-2)&(O<z.stop*F+2)]
        f,vt,ex=fine(A,OO); W.append(dict(t=round(t),off=round(o+float(l[i])+f,2),raw=round(o+float(l[i]),2),c=round(float(x[i]),2),q=round(q,1),v=vt,e=round(ex,1)))
    return dict(score=round(sc,3),k=k,off=round(o,2),alt=[(round(r[0],3),r[1],round(r[2],1)) for r in res[1:3]],win=W)
def bons(r): return [w for w in r["win"] if w["q"]>=5 and w["v"]>=6 and w["v"]>=1.6*w["e"]]
def cost(c,p,k,o):  # fala coberta por legenda
    s=0
    for a,b,_ in c:
        i=int((a*k+o)/F); j=int((min(b,a+6)*k+o)/F); x=p[max(i,0):max(j,1)]; s+=float(x.sum())-.3*len(x)
    return s
def corrige(c,p,R=150):
    X=[]
    for m in ("c","l","t"):
        x=_corr(c,p,R,m)
        if x[0] is None: return x
        X.append(x)
    c0,l0,t0=X; n=lambda x:x[1]["depois"]
    r=l0 if n(l0)>n(c0)+.012 else c0
    W=[w["v"]/w["e"] for w in t0[1]["r"]["win"] if w["e"]]
    forte=len(W)>5 and np.median(W)>=4 and t0[1]["resto"] is not None and r[1]["resto"] is not None and t0[1]["resto"]<r[1]["resto"]/2 and r[1]["resto"]>.15 and n(t0)>=n(r)
    return t0 if forte or n(t0)>n(r)+.03 else r
def _corr(c,p,R,modo):
    """devolve (nova, info). mapa: video = k*t + off(t)"""
    r=measure(c,p,R); k=K[r["k"]]; g=bons(r)
    if len(g)<3: return None,dict(r=r,erro="medida fraca")
    T=np.array([w["t"] for w in g],float); O=np.array([w["off"] for w in g])
    S=np.array([np.median(O[max(0,i-1):i+2]) for i in range(len(O))]); 
    if len(O)>2: S[0]=O[0] if abs(O[0]-O[1])<.6 or (g[0]["v"]>2.5*g[0]["e"]) else S[1]; S[-1]=O[-1] if abs(O[-1]-O[-2])<.6 or g[-1]["v"]>2.5*g[-1]["e"] else S[-2]
    if modo=="c": fn=lambda t:np.full(len(t),np.median(O)); tipo="constante %.2f"%np.median(O)
    else:
        A=np.polyfit(T,S,1)
        for _ in range(4):
            e=np.abs(np.polyval(A,T)-S); A=np.polyfit(T,S,1,w=1/(.1+e))
        if modo=="l": fn=lambda t:np.polyval(A,t); tipo="linear %.2f a %.2f"%(np.polyval(A,0),np.polyval(A,T[-1]))
        else:
            X=[T[0]];Y=[S[0]]; cuts=[]
            for i in range(1,len(T)):
                if abs(S[i]-S[i-1])>=.6:
                    m=[q for q in c if T[i-1]-120<q[0]*k+S[i-1]<T[i]+120]; best=None
                    for n in range(len(m)+1):
                        v=cost(m[:n],p,k,S[i-1])+cost(m[n:],p,k,S[i])
                        if best is None or v>best[0]: best=(v,n)
                    n=best[1]; x=(m[n][0]*k+S[i-1]-.01) if n<len(m) else T[i]; x=min(max(x,X[-1]+.01),1e9); X+=[x,x+.005]; Y+=[S[i-1],S[i]]; cuts.append((round(x),round(float(S[i-1]),2),round(float(S[i]),2)))
                    if T[i]>x+.01: X.append(T[i]); Y.append(S[i])
                else: 
                    if T[i]>X[-1]: X.append(T[i]); Y.append(S[i])
            fn=lambda t:np.interp(t,X,Y); tipo="trechos %.2f a %.2f cortes %s"%(S.min(),S.max(),cuts)
    a=np.array([x[0] for x in c])*k; b=np.array([x[1] for x in c])*k; m0=np.median(O); o=fn(a+m0); a2=a+o; b2=b+o
    N=[]
    for i in range(len(c)):
        if b2[i]<=.2: continue
        N.append([max(0,float(a2[i])),float(b2[i]),c[i][2]])
    N.sort(key=lambda x:x[0])
    for i in range(len(N)-1):
        if N[i][1]>N[i+1][0] and c[i][1]<=c[min(i+1,len(c)-1)][0]+.01: N[i][1]=max(N[i][0]+.3,N[i+1][0]-.02)
    r2=measure(N,p,30); g2=[w for w in bons(r2) if w["v"]>=8 and w["v"]>=2*w["e"]] or bons(r2); D=[w["off"] for w in g2]
    return N,dict(r=r,r2=r2,tipo=("fps "+r["k"]+"; " if r["k"]!="1" else "")+tipo,antes=r["score"],depois=r2["score"],resto=round(float(np.median(np.abs(D))),2) if D else None,pior=max(((abs(w["off"]),w["t"]//60,w["off"]) for w in g2),default=None),nw=len(g2),perdidas=len(c)-len(N))
def f2(t): ms=int(round(t*1000)); return "%02d:%02d:%02d,%03d"%(ms//3600000,ms//60000%60,ms//1000%60,ms%1000)
Q=200
def trecho(v,t,q=Q):
    from faster_whisper.vad import get_vad_model
    b=subprocess.run(["ffmpeg","-v","quiet","-ss",str(t),"-t",str(q),"-i",v,"-map","0:a:0","-ac","1","-ar","16000","-f","s16le","-"],capture_output=True).stdout
    a=np.frombuffer(b[:len(b)//2*2],np.int16).astype(np.float32)/32768
    if len(a)<16000*60: return None
    a=np.pad(a,(0,(-len(a))%512)); return np.ravel(get_vad_model()(a))
def mede(c,s,t):
    n=len(s); d=[[a-t,b-t,x] for a,b,x in c if b>t-30 and a<t+n*F+30]; z=(s>.5).astype(np.float32)
    if len(d)<8 or z.mean()<.05: return None
    p=int(30/F); M=np.zeros(n+2*p,np.float32); M[:]=mask([[a+30,b+30,x] for a,b,x in d],n+2*p); y=np.zeros(n+2*p,np.float32); y[p:p+n]=z-z.mean()
    x,l=xc(y,M,20); i=x.argmax(); far=np.abs(l-l[i])>2; q=float(x[i]/(x[far].std()+1e-6))
    A=np.array([e[0] for e in d])+l[i]; O=onset(None,s); A=A[(A>0)&(A<n*F)]
    if len(A)<6: return None
    f,v,e=fine(A,O); return round(float(l[i])+f,2),round(q,1),v,round(e,1)


def por_amostras(v, c, segundos):
    """Oito trechos de 200 s em vez do arquivo inteiro. Responde só quando a sincronia é evidente (devolve os desvios); na menor dúvida, None."""
    if Path(v).suffix.lower() not in ('.mkv', '.mp4', '.m4v', '.webm'):
        return None
    ok = lambda r: bool(r and r[1] >= 4 and r[2] >= 6 and r[2] >= 1.7 * r[3])
    R = {}
    for q in (.06, .93, .5, .8, .2, .35, .65, .88):
        a = round(segundos * q)
        s = trecho(str(v), a)
        R[q] = mede(c, s, a) if s is not None else None
        if ok(R[q]) and abs(R[q][0]) > .7:
            return None
    G = [r[0] for r in R.values() if ok(r)]
    if len(G) >= 4 and (ok(R[.93]) or ok(R[.88])) and (ok(R[.06]) or ok(R[.2]) or ok(R[.35])) and abs(np.median(G)) <= .45:
        return [float(x) for x in G]
    return None


def escreve(dst, N):
    """Grava a legenda (UTF-8 com BOM, CRLF). A que já existia vai antes para 'Legendas anteriores'."""
    import shutil, stat
    dst = Path(dst)
    ro = False
    if dst.exists():
        q = dst.parent / 'Legendas anteriores'
        q.mkdir(exist_ok=True)
        b, n = q / dst.name, 2
        while b.exists() and b.read_bytes() != dst.read_bytes():
            b, n = q / f'{dst.stem} ({n}){dst.suffix}', n + 1
        if not b.exists():
            shutil.copy2(dst, b)
        ro = not os.stat(dst).st_mode & stat.S_IWRITE
        if ro:
            os.chmod(dst, stat.S_IWRITE | stat.S_IREAD)
    t = '\r\n'.join(f'{i}\r\n{f2(a)} --> {f2(b)}\r\n' + x.replace('\n', '\r\n') + '\r\n' for i, (a, b, x) in enumerate(N, 1))
    tmp = dst.with_name(dst.name + '.parcial')
    tmp.write_bytes(b'\xef\xbb\xbf' + t.encode('utf-8'))
    os.replace(tmp, dst)
    if ro:
        os.chmod(dst, stat.S_IREAD)
    v = parse(dec(dst.read_bytes()))
    assert len(v) == len(N) and [x[2] for x in v] == [x[2] for x in N], f'releitura diferente: {dst}'
    return dst


def segura(i, folga=False):
    """A correção medida é boa o bastante para gravar sozinha?"""
    return bool(i.get('resto') is not None and i['pior'] and (i['resto'] <= .2 and i['pior'][0] <= .6 or i['resto'] <= .12 and i['pior'][0] <= 1.1)
                and i['nw'] >= 5 and i['perdidas'] <= 2)


def auditoria(v, c, segundos):
    """Segundo método, independente do primeiro: 'OK', 'ERRO' ou 'FRACO' (pouca voz para medir) e os desvios."""
    R = []
    if Path(v).suffix.lower() in ('.mkv', '.mp4', '.m4v', '.webm'):  # aqui a leitura por saltos é confiável
        for q in (.12, .35, .6, .85):
            a = round(segundos * q)
            s = trecho(str(v), a)
            R.append(mede(c, s, a) if s is not None else None)
    else:
        z = voz(v)
        R = [mede(c, z[int(t / F):int((t + 300) / F)], int(t / F) * F) for t in range(60, int(len(z) * F) - 150, 330)]
    G = [r for r in R if r and r[1] >= 4 and r[2] >= 6 and r[2] >= 1.7 * r[3]]
    d = [float(r[0]) for r in G]
    return ('FRACO' if len(G) < 2 else 'OK' if max(map(abs, d)) <= .75 else 'ERRO'), d
