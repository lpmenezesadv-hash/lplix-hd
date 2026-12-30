"""Etapa 1. Só lê. Vídeos, legendas (idioma pelo texto), downloads incompletos, executáveis e compactados.

python -B inventario.py J: [--base Diversos] [--pular "Shows,DVDs"] [--min 9]
Pode ser interrompido: retoma de onde parou. Também aceita uma pasta: J:/1080p
"""
from concurrent.futures import ThreadPoolExecutor
from comum import *

for k in ('base', 'pular'):
    v = opcao(k)
    if v:
        CFG[k] = v.strip('/\\') if k == 'base' else [x.strip().replace('\\', '/') for x in v.split(',')]
grava(CONFIG, CFG)
T, solto = trava(), Prazo()
JV, JL = AQUI / 'videos.jsonl', AQUI / 'legendas.jsonl'
tem = {(v['p'], v['bytes']): v for v in linhas(JV)}
teml = {(v['p'], v['bytes']): v for v in linhas(JL)}
videos, legs, outros, dvds = [], [], {'perigo': [], 'compactados': [], 'propaganda': [], 'isos': []}, set()
for pasta, fs in percorre():
    if pasta.name.upper() == 'VIDEO_TS':
        dvds.add(rel(pasta.parent))
        continue
    for n in fs:
        p, e = pasta / n, Path(n).suffix.lower()
        try:
            b = p.stat().st_size
        except OSError:
            continue
        if e == '.iso':
            try:
                filme = disco_de_filme(p)
            except OSError:
                filme = 'ilegível'  # segue como vídeo e aparece entre os que não abrem
            if not filme:
                outros['isos'].append(rel(p))
                continue
        if e in VIDEO:
            if b < 50e6 and PROPAGANDA.search(n) or re.search(r'\bsample\b', str(p), re.I):
                outros['propaganda'].append(rel(p))
            else:
                videos.append((p, b))
        elif e in LEGENDA:
            legs.append((p, b))
        elif e in PERIGO:
            outros['perigo'].append(rel(p))
        elif e in ('.rar', '.zip', '.7z', '.001') and b > 50e6:
            outros['compactados'].append(rel(p))


def vazio(p, b):
    """Blocos zerados em 24 pontos: sinal de download que não terminou."""
    z = 0
    with open(p, 'rb', buffering=0) as f:
        for i in range(24):
            f.seek(int(b * (i + .5) / 24))
            z += not any(f.read(4096))
    return z


def um(x):
    p, b = x
    if solto.acabou():
        return
    try:
        d = {'p': rel(p), 'bytes': b, **sonda(p), 'vazio': vazio(p, b) if b > 5e7 else 0}
    except OSError as e:
        d = {'p': rel(p), 'bytes': b, 'segundos': 0, 'erro': str(e)[:120], 'audios': [], 'internas': [], 'vazio': 0}
    if not d['segundos']:
        vivo()
    tem[d['p'], b] = d
    anota(JV, d)


for p, b in legs:
    if (rel(p), b) in teml or solto.acabou():
        continue
    try:
        l, n = idioma(dec(p.read_bytes())) if p.suffix.lower() != '.idx' and b < 3e6 else ('imagem', 0)
    except OSError as e:
        vivo()
        l, n = 'erro', 0
    d = {'p': rel(p), 'bytes': b, 'idioma': l, 'palavras': n}
    teml[d['p'], b] = d
    anota(JL, d)
with ThreadPoolExecutor(2) as x:
    list(x.map(um, [v for v in videos if (rel(v[0]), v[1]) not in tem]))
V = [tem[rel(p), b] for p, b in videos if (rel(p), b) in tem]
L = [teml[rel(p), b] for p, b in legs if (rel(p), b) in teml]
if PASTA:  # inventário de uma pasta não apaga o resto do HD
    velho = le(AQUI / 'inventario.json')
    fora = lambda a: not (a['p'] if isinstance(a, dict) else a).lower().startswith(PASTA.lower() + '/')
    V += [a for a in velho.get('videos', []) if fora(a)]
    L += [a for a in velho.get('legendas', []) if fora(a)]
    for k in outros:
        outros[k] += [a for a in velho.get(k, []) if fora(a)]
    dvds |= {a for a in velho.get('dvds', []) if fora(a)}
grava(AQUI / 'inventario.json', {'videos': V, 'legendas': L, 'dvds': sorted(dvds), **outros})
falta = len(videos) - sum((rel(p), b) in tem for p, b in videos)
print(f'HD {NOME} ({LETRA}:) | BASE {BASE} | estado em {AQUI}')
print(len(V), 'vídeos lidos;', falta, 'por ler;', len(L), 'legendas;', len(dvds), 'DVDs em pastas VIDEO_TS (ficam onde estão)')
from collections import Counter
print('idioma das legendas:', dict(Counter(l['idioma'] for l in L)))
for nome, lista in (('não abrem', [v['p'] for v in V if not v['segundos']]), ('incompletos (blocos vazios)', [f"{v['vazio']}/24 {v['p']}" for v in V if v['vazio']]),
                    ('EXECUTÁVEIS, não abrir', outros['perigo']), ('compactados grandes', outros['compactados']), ('ISO que não é de filme (fica onde está)', outros['isos'])):
    if lista:
        print(f'{nome}: {len(lista)}', *lista[:15], sep='\n   ')
print('INCOMPLETO: rode de novo' if falta else 'INVENTÁRIO COMPLETO')
