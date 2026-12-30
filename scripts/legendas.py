"""Etapa 4. Legendas em português do Brasil.

python -B legendas.py J: situacao            quem tem, quem falta -> legendas.csv e falta_baixar.json
python -B legendas.py J: quadros             folhas de imagens dos que faltam: ver se há legenda gravada na imagem
python -B legendas.py J: internas            tira a legenda pt-br de dentro do vídeo quando não há uma ao lado
python -B legendas.py J: instalar            instala o que está em baixadas.json, já sincronizado e conferido
python -B legendas.py J: conferir [--gravar] mede as que já existiam e corrige só quando o erro é claro
python -B legendas.py J: auditar             confere tudo o que foi gravado aqui por um segundo método
Todos aceitam --min N (para em N minutos; rodar de novo continua).

baixadas.json, escrito por legendas_api.py (ou à mão, para uma legenda que você já tem): [{"video": "<caminho no HD>", "arquivo": "C:/.../x.zip", "dentro": "CD1", "site": "opensubtitles 123"}]
imagem.json: {"<vídeo>": "pt-br"} para os que têm legenda gravada na imagem, vistos nas folhas.
"""
import csv, io, zipfile
from comum import *

SIT = {'pt-br ao lado', 'pt-br interna', 'gravada na imagem', 'áudio em português'}
FEITO, EXIST, REVER, AUDITA = (AQUI / f for f in ('leg_feitas.jsonl', 'leg_existentes.jsonl', 'leg_rever.jsonl', 'leg_auditoria.jsonl'))
PT = re.compile(r'^(por|pt|pob|ptb|pt-br)$', re.I)


def com_menu(v):
    """ISO: a legenda está dentro do disco e se escolhe no menu dele."""
    return v['p'].lower().endswith('.iso')


def alvos():
    inv = {v['p']: v for v in le(AQUI / 'inventario.json')['videos']}
    lingua = {l['p']: l['idioma'] for l in le(AQUI / 'inventario.json')['legendas']}
    out = []
    for t in plano():
        if t['situacao'] in ('ok', 'duas versões') and t.get('legendar'):
            out += [(t, inv[v['p']]) for v in t['videos'] if v['p'] in inv and inv[v['p']]['segundos'] > 240 and not com_menu(v)]
    for f in BASE.glob('*/*/*/LPLIX/ficha.json') if BASE.exists() else []:  # títulos já organizados
        d, ja = le(f), {v['p'] for _, v in out}
        for v in d['videos']:
            p = rel(BASE / v['arquivo'])
            if p in inv and p not in ja and inv[p]['segundos'] > 240 and not com_menu(inv[p]):
                out.append(({'titulo': d['titulo'], 'original': d['titulo_original'], 'ano': d['ano'], 'genero': f.parents[2].name, 'situacao': 'ok',
                             'tmdb': (d.get('ids') or {}).get('tmdb'), 'tipo_tmdb': 'tv' if d.get('temporadas') else 'movie',
                             'videos': [{'p': rel(BASE / x['arquivo']), 'temporada': x.get('temporada'), 'episodio': x.get('episodio')} for x in d['videos']]}, inv[p]))
    return out, lingua


def le_legenda(p, fps=0):
    from sincronia import parse
    return parse(dec(Path(p).read_bytes()), fps or 23.976)


def estado(v, lingua):
    s = ativa(DISCO / v['p'])
    if s:
        l = idioma(dec(s.read_bytes()))[0]
        if l != 'pt-br':
            return f'{l} ao lado', s
        return 'pt-br ao lado', s
    pasta, nome = (DISCO / v['p']).parent, Path(v['p']).stem.lower()
    outra = next((x for x in pasta.iterdir() if x.suffix.lower() in ('.ass', '.ssa', '.sub', '.vtt') and x.stem.lower().startswith(nome)), None)
    if outra and outra.stat().st_size < 3e6 and idioma(dec(outra.read_bytes()))[0].startswith('pt'):
        return 'pt em outro formato', outra
    if any(PT.match(i[0] or '') or re.search(r'portug|brasil|brazil|pt-?br', i[1] or '', re.I) for i in v['internas']):
        return 'pt-br interna', None
    if IMAGEM.get(v['p'], '').startswith('pt'):
        return 'gravada na imagem', None
    if v['audios'] and all(PT.match(a or '') for a in v['audios']):
        return 'áudio em português', None
    return 'sem legenda', None


def situacao():
    A, lingua = alvos()
    linhas_, falta, cont = [], [], {}
    for t, v in A:
        e, s = estado(v, lingua)
        cont[e] = cont.get(e, 0) + 1
        linhas_.append((t['genero'], f"{t['titulo']} ({t['ano']})", e, 'incompleto' if v['vazio'] else '', v['p']))
        if e not in SIT and e != 'pt em outro formato' and not v['vazio']:
            irmaos = [x['p'] for x in t['videos']] if t['situacao'] == 'ok' and t.get('tipo_tmdb') != 'tv' else [v['p']]
            falta.append({'video': v['p'], 'titulo': t['titulo'], 'original': t['original'], 'ano': t['ano'], 'tem': e, 'minutos': round(v['segundos'] / 60),
                          'fps': v.get('fps'), 'tmdb': t.get('tmdb'), 'tipo_tmdb': t.get('tipo_tmdb'), 'partes': len(irmaos), 'parte': irmaos.index(v['p']) + 1, 'temporada': next((x.get('temporada') for x in t.get('videos', []) if x['p'] == v['p']), None),
                          'episodio': next((x.get('episodio') for x in t.get('videos', []) if x['p'] == v['p']), None)})
    with (AQUI / 'legendas.csv').open('w', encoding='utf-8-sig', newline='') as f:
        csv.writer(f, delimiter=';').writerows([('gênero', 'título', 'situação', 'vídeo', 'arquivo'), *sorted(linhas_)])
    grava(AQUI / 'falta_baixar.json', falta)
    print(len(A), 'vídeos |', cont, '| a baixar:', len(falta))
    for f in falta:
        ep = f" T{f['temporada']}E{f['episodio']}" if f['temporada'] else ''
        print(f"  {f['titulo']}{ep} | {f['original']} ({f['ano']}) {f['minutos']} min {f['fps']} fps | {f['tem']} | {Path(f['video']).name}")


def quadros():
    from concurrent.futures import ThreadPoolExecutor
    from PIL import Image, ImageDraw
    F = [f for f in le(AQUI / 'falta_baixar.json', []) if f['video'] not in IMAGEM and f['tem'] == 'sem legenda']
    out = AQUI / 'folhas'
    out.mkdir(exist_ok=True)
    T, ps = trava(), Prazo()

    def g(x):
        i, f = x
        linha = Image.new('RGB', (1920, 150))
        for k in range(8):
            if ps.acabou():
                return
            r = subprocess.run(['ffmpeg', '-v', 'quiet', '-ss', str(f['minutos'] * 60 * (.12 + .1 * k)), '-i', str(DISCO / f['video']), '-frames:v', '1', '-vf', 'scale=480:-2',
                                '-f', 'image2pipe', '-c:v', 'mjpeg', '-'], capture_output=True).stdout
            if r:
                im = Image.open(io.BytesIO(r)).convert('RGB')
                w, h = im.size
                im = im.crop((0, int(h * .45), w, h))
                linha.paste(im.resize((240, int(im.height / 2))), (k * 240, 14))
        ImageDraw.Draw(linha).text((2, 1), f"{i} {f['titulo']} ({f['ano']})".encode('latin1', 'replace').decode('latin1'), fill='yellow')
        return linha
    for a in range(0, len(F), 7):
        p = out / (hashlib.md5(json.dumps([f['video'] for f in F[a:a + 7]]).encode()).hexdigest()[:8] + '.jpg')
        if not p.exists() and not ps.acabou():
            with ThreadPoolExecutor(2) as x:
                ls = list(x.map(g, enumerate(F[a:a + 7], a)))
            if None not in ls:
                s = Image.new('RGB', (1920, 150 * len(ls)))
                for n, l in enumerate(ls):
                    s.paste(l, (0, 150 * n))
                s.save(p, quality=80)
        print(p if p.exists() else 'FALTA', '|', *[f"{i} {f['video']}" for i, f in enumerate(F[a:a + 7], a)], sep='\n   ')


def abre(b):
    """Texto da legenda: .zip lido só na memória, nunca extraído, ou arquivo solto."""
    a = Path(b['arquivo'])
    if a.suffix.lower() != '.zip':
        return dec(a.read_bytes())
    with zipfile.ZipFile(a) as z:
        L = [i for i in z.infolist() if Path(i.filename).suffix.lower() in ('.srt', '.sub', '.ssa', '.ass', '.txt') and i.file_size < 3e6
             and (b.get('dentro') or '').lower() in i.filename.lower()]
        if not L:
            raise ValueError('nenhuma legenda dentro do zip')
        return dec(z.read(max(L, key=lambda i: (not i.filename.lower().endswith('.txt'), i.file_size))))


def instala(v, texto, origem, lingua_pedida='pt-br'):
    from sincronia import corrige, escreve, parse, segura, voz
    l, n = idioma(texto)
    c = parse(texto, v.get('fps') or 23.976)
    d = {'p': v['p'], 'origem': origem, 'idioma': l, 'falas': len(c)}
    if l != lingua_pedida and not (l == 'pt-br' and lingua_pedida == 'pt-pt'):
        d['r'] = f'REVER: o texto está em {l}, não em {lingua_pedida}'
    elif len(c) < v['segundos'] / 60:
        d['r'] = 'REVER: poucas falas, parece legenda parcial'
    else:
        z = voz(DISCO / v['p'])
        N, i = corrige(c, z, 150)
        if N is None or not segura(i):
            N2, i2 = corrige(c, z, 600)
            if N2 is not None and (N is None or segura(i2)):
                N, i = N2, i2
        d.update({k: i.get(k) for k in ('tipo', 'antes', 'depois', 'resto', 'pior', 'nw', 'perdidas')})
        if N is None or not segura(i):
            d['r'] = 'REVER: sincronia sem medida segura' + ('' if N is None else f" (resto {i['resto']})")
        else:
            escreve((DISCO / v['p']).with_suffix('.srt'), N)
            d['r'] = 'GRAVADA'
    anota(FEITO if d['r'] == 'GRAVADA' else REVER, d)
    print(d['r'], '|', v['p'][-60:], '|', d.get('tipo', ''), '| resto', d.get('resto'), flush=True)


def instalar():
    inv, B = {v['p']: v for v in le(AQUI / 'inventario.json')['videos']}, le(AQUI / 'baixadas.json', [])
    T, ps, ja = trava(), Prazo(), {(x['p'], x['origem']) for x in linhas(FEITO) + linhas(REVER)}
    for b in B:
        o = b.get('site') or b['arquivo']
        if (b['video'], o) in ja or ps.acabou():
            continue
        if b['video'] not in inv:
            print('VÍDEO NÃO ESTÁ NO INVENTÁRIO', b['video'])
            continue
        try:
            instala(inv[b['video']], abre(b), o, b.get('idioma', 'pt-br'))
        except Exception as e:
            vivo()
            print('FALHOU', b['video'][-60:], type(e).__name__, str(e)[:120])
    print('faltam:', sum((b['video'], b.get('site') or b['arquivo']) not in {(x['p'], x['origem']) for x in linhas(FEITO) + linhas(REVER)} for b in B))


def internas():
    from sincronia import escreve
    A, lingua = alvos()
    T, ps = trava(), Prazo()
    for t, v in A:
        e, s = estado(v, lingua)
        if ps.acabou() or e not in ('pt-br interna', 'pt em outro formato'):
            continue
        destino = (DISCO / v['p']).with_suffix('.srt')
        if destino.exists():
            continue
        if s:
            escreve(destino, le_legenda(s, v.get('fps')))
            print('CONVERTIDA', v['p'][-70:], flush=True)
            continue
        ks = [k for k, i in enumerate(v['internas']) if PT.match(i[0] or '') or re.search(r'portug|brasil|brazil|pt-?br', i[1] or '', re.I)]
        ks = [k for k in ks if v['internas'][k][2] in ('subrip', 'ass', 'ssa', 'mov_text', 'webvtt', 'text')]
        melhor = None
        for k in ks:
            from sincronia import parse
            r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(DISCO / v['p']), '-map', f'0:s:{k}', '-f', 'srt', '-'], capture_output=True).stdout
            c, l = parse(dec(r)), idioma(dec(r))[0]
            if l == 'pt-br' and (not melhor or len(c) > len(melhor)):
                melhor = c
        if melhor:
            escreve(destino, melhor)
            print('TIRADA DO VÍDEO', len(melhor), 'falas', v['p'][-70:], flush=True)
        else:
            print('interna em formato de imagem ou de outro idioma: fica como está', v['p'][-70:], flush=True)


def conferir():
    import numpy as np
    from sincronia import corrige, escreve, por_amostras, voz
    A, lingua = alvos()
    T, ps, ja = trava(), Prazo(), {x['p'] for x in linhas(EXIST) if x['r'] != 'SERIA CORRIGIDA' or '--gravar' not in sys.argv} | {x['p'] for x in linhas(FEITO)}
    fila = [(t, v, ativa(DISCO / v['p'])) for t, v in A if v['p'] not in ja and not v['vazio']]
    fila = sorted((x for x in fila if x[2]), key=lambda x: x[1]['bytes'])
    for t, v, s in fila:
        if ps.acabou():
            break
        d = {'p': v['p'], 'legenda': rel(s)}
        try:
            c = le_legenda(s, v.get('fps'))
            am = por_amostras(DISCO / v['p'], c, v['segundos']) if v['bytes'] > 9e8 and voz(DISCO / v['p'], True) is None else None
            N, i = (None, {}) if am else corrige(c, voz(DISCO / v['p']), 150)
            if am:
                d.update(r='EM SINCRONIA', tipo='por amostras', desvio=round(float(np.median(am)), 2))
            elif N is None or i['resto'] is None or i['nw'] < 5:
                d['r'] = 'SEM MEDIDA'
            else:
                z = np.abs(np.sort([x[0] for x in N]) - np.sort([x[0] for x in c])) if len(N) == len(c) else np.array([99.])
                p95, med = float(np.percentile(z, 95)), float(np.median(z))
                W = [w['v'] / w['e'] for w in i['r2']['win'] if w['e']]
                d.update(tipo=i['tipo'], resto=i['resto'], pior=i['pior'], desvio=round(med, 2), p95=round(p95, 2))
                if max(med, p95 * .7) <= .45:
                    d['r'] = 'EM SINCRONIA'
                elif i['resto'] <= .15 and i['pior'][0] <= .6 and i['perdidas'] <= 2 and W and np.median(W) >= 2.2:
                    d['r'] = 'CORRIGIDA' if '--gravar' in sys.argv else 'SERIA CORRIGIDA'
                    if '--gravar' in sys.argv:
                        escreve(s, N)
                else:
                    d['r'] = 'DÚVIDA'
        except Exception as e:
            vivo()
            d.update(r='ERRO', erro=f'{type(e).__name__}: {str(e)[:100]}')
        anota(EXIST, d)
        print(d['r'], '|', v['p'][-60:], '|', d.get('tipo', d.get('erro', ''))[:70], '| desvio', d.get('desvio'), flush=True)
    ult = {x['p']: x['r'] for x in linhas(EXIST)}
    print('faltam', sum(v['p'] not in ult for _, v, _ in fila), '|', {r: list(ult.values()).count(r) for r in set(ult.values())})


def auditar():
    from sincronia import auditoria
    inv, T, ps = {v['p']: v for v in le(AQUI / 'inventario.json')['videos']}, trava(), Prazo()
    ja = {x['p'] for x in linhas(AUDITA)}
    fila = list(dict.fromkeys([x['p'] for x in linhas(FEITO)] + [x['p'] for x in linhas(EXIST) if x['r'] == 'CORRIGIDA']))
    for p in fila:
        if p in ja or ps.acabou() or p not in inv:
            continue
        vivo()
        r, d = auditoria(DISCO / p, le_legenda(ativa(DISCO / p)), inv[p]['segundos'])
        anota(AUDITA, {'p': p, 'r': r, 'desvios': d})
        print(r, p[-60:], d, flush=True)
    print('auditadas:', len({x['p'] for x in linhas(AUDITA)}), 'de', len(fila))


if __name__ == '__main__':
    IMAGEM = le(AQUI / 'imagem.json')
    cmd = {f.__name__: f for f in (situacao, quadros, internas, instalar, conferir, auditar)}
    if len(sys.argv) < 2 or sys.argv[1] not in cmd:
        sys.exit(__doc__)
    cmd[sys.argv[1]]()
