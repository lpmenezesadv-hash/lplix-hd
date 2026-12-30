"""Etapa 6. Trailers: mostra os links e legenda os arquivos que o dono já tem. Não baixa nada do YouTube.

python -B trailers.py J: links        trailers indicados pelo TMDB -> trailers_links.csv, com o endereço para assistir
python -B trailers.py J: registrar    recebe os .mp4 que o dono pôs em <estado>/trailers_meus/
python -B trailers.py J: transcrever  Whisper nos que estão no idioma original -> trailers_falas/<nome>.json
python -B trailers.py J: montar       falas + trailers_traducoes/<nome>.json -> trailer.srt
Nome em trailers_meus: o da primeira coluna de "links", como movie-1.mp4 ou tv-5-t02.mp4 (um por temporada).
Se já houver legenda em português, ponha ao lado com o mesmo nome (movie-1.srt). Áudio dublado: movie-1.pt.mp4.
"""
import csv, shutil
from comum import *
from coletor import API, pega, tm

MEUS, FALAS, TRAD = AQUI / 'trailers_meus', AQUI / 'trailers_falas', AQUI / 'trailers_traducoes'


def pedidos():
    """(chave, nome do arquivo, dados para a busca): um por filme, um por temporada de série."""
    for t in do_plano():
        f = {k: t[k] for k in ('titulo', 'original', 'ano', 'tipo_tmdb', 'tmdb', 'chave')}
        temps = sorted({v.get('temporada') for v in t['videos'] if v.get('temporada')}) if t['tipo_tmdb'] == 'tv' else []
        if not temps:
            yield t['chave'], 'trailer', f
        for n in temps:
            s = next((s for s in le(TITULOS / t['chave'] / 'ficha.json').get('temporadas') or [] if s['numero'] == n), {})
            ano = next((int(e['exibido'][:4]) for e in s.get('episodios', []) if e.get('exibido')), t['ano'])
            yield f"{t['chave']}/t{n:02}", f'trailer-t{n:02}', {**f, 'ano': ano, 'temporada': n}


def links():
    MEUS.mkdir(exist_ok=True)
    ps, L, sem = Prazo(), [], []
    for k, base, f in pedidos():
        if ps.acabou():
            break
        if (TITULOS / f['chave'] / f'{base}.mp4').exists():
            continue
        n, vs = f.get('temporada'), {}
        for lg in ('pt-BR', 'en-US'):
            try:
                r = pega(tm, f"{API}/{f['tipo_tmdb']}/{f['tmdb']}{f'/season/{n}' if n else ''}/videos", language=lg).json()['results']
            except Exception as e:
                print('sem resposta', k, type(e).__name__)
                continue
            for v in r:
                if v['site'] == 'YouTube' and v['type'] in ('Trailer', 'Teaser'):
                    vs.setdefault(v['key'], v)
        melhores = sorted(vs.values(), key=lambda v: (v['iso_639_1'] != 'pt', v['type'] != 'Trailer', not v.get('official')))[:3]
        if not melhores:
            sem.append(f"{f['titulo']} ({f['ano']})" + (f' temporada {n}' if n else ''))
        L += [(k.replace('/', '-'), f"{f['titulo']} ({f['ano']})", n or '', v['iso_639_1'], 'https://www.youtube.com/watch?v=' + v['key']) for v in melhores]
    with (AQUI / 'trailers_links.csv').open('w', encoding='utf-8-sig', newline='') as a:
        csv.writer(a, delimiter=';').writerows([('nome do arquivo', 'título', 'temporada', 'idioma', 'endereço'), *L])
    for l in L:
        print(*l, sep=' | ')
    print(len({l[0] for l in L}), 'com link | sem link:', sem, '| pasta dos seus arquivos:', MEUS)


def registrar():
    MEUS.mkdir(exist_ok=True)
    P = {k.replace('/', '-'): (base, f) for k, base, f in pedidos()}
    for v in sorted(MEUS.glob('*.mp4')):
        dublado = v.stem.lower().endswith('.pt')
        nome = v.stem[:-3] if dublado else v.stem
        if nome not in P:
            print('NOME DESCONHECIDO', v.name)
            continue
        base, f = P[nome]
        i, d = sonda(v), TITULOS / f['chave']
        if i['video'] != 'h264' or not i['audios'] or not 15 <= i['segundos'] <= 600:
            print('NÃO SERVE (precisa ser H.264, com som, de 15 s a 10 min)', v.name)
            continue
        if (d / f'{base}.mp4').exists():
            print('já registrado', v.name)
            continue
        d.mkdir(parents=True, exist_ok=True)
        srt = v.with_suffix('.srt')
        if srt.exists():
            grava(d / f'{base}.srt', b'\xef\xbb\xbf' + dec(srt.read_bytes()).encode('utf-8'))
        shutil.copyfile(v, d / f'{base}.parcial')
        (d / f'{base}.parcial').replace(d / f'{base}.mp4')
        grava(d / f'{base}.json', {'arquivo': f'{base}.mp4', 'fonte': 'arquivo do dono', 'idioma': 'dublado em português' if dublado else 'original, sem legenda em português',
                                   'legenda': f'{base}.srt' if srt.exists() else None, 'altura': i['altura']})
        print('REGISTRADO', v.name, '|', f['titulo'], '| com legenda' if srt.exists() else '| dublado' if dublado else '| falta legendar')


def alvos():
    """Trailers no idioma original e ainda sem legenda em português."""
    for k, base, f in pedidos():
        j, v = le(TITULOS / f['chave'] / f'{base}.json'), TITULOS / f['chave'] / f'{base}.mp4'
        if 'original' in str(j.get('idioma')) and v.exists() and not j.get('legenda'):
            yield k.replace('/', '-'), v


def corta(ws):
    """Agrupa palavras em falas curtas: pausa, fim de frase, 84 letras ou 6 segundos."""
    out, g = [], []
    for w in ws:
        if g and (w.start - g[-1].end > 0.7 or w.end - g[0].start > 6 or len(''.join(x.word for x in g) + w.word) > 84
                  or re.search(r'[.!?…]["”]?$', g[-1].word) and (g[-1].end - g[0].start > 1.2 or w.start - g[-1].end > 0.25)):
            out.append(g)
            g = []
        g.append(w)
    return out + ([g] if g else [])


def som(v):
    """Áudio em 16 kHz mono pelo ffmpeg (o leitor do faster-whisper não funciona com o PyAV instalado)."""
    import numpy as np
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(v), '-map', '0:a:0', '-af', 'aresample=async=1:first_pts=0', '-ac', '1', '-ar', '16000',
                        '-f', 's16le', '-'], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768


def transcrever():
    ps = Prazo()
    fila = [(k, v) for k, v in alvos() if not (FALAS / f'{k}.json').exists()]
    print(len(fila), 'a transcrever', flush=True)
    if not fila:
        return
    m = modelo_de_voz('large-v3')
    FALAS.mkdir(parents=True, exist_ok=True)
    for k, v in fila:
        if ps.acabou():
            break
        try:
            a = som(v)
            op = dict(beam_size=5, word_timestamps=True, condition_on_previous_text=False, language_detection_segments=4)
            segs, i = m.transcribe(a, vad_filter=True, vad_parameters={'min_silence_duration_ms': 400}, **op)
            segs = list(segs)
            if len(segs) < max(3, len(a) / 16000 / 30):  # música alta engana o filtro de voz: tenta sem ele
                segs, i = m.transcribe(a, vad_filter=False, hallucination_silence_threshold=2, **op)
            fs = []
            for s in segs:
                for g in corta(s.words or []):
                    fs.append({'n': len(fs) + 1, 'de': round(g[0].start, 2), 'ate': round(g[-1].end, 2), 'fala': ''.join(w.word for w in g).strip(),
                               'certeza': round(sum(w.probability for w in g) / len(g), 2)})
            (FALAS / f'{k}.json').write_text(json.dumps({'chave': k, 'idioma': i.language, 'certeza_idioma': round(i.language_probability, 2),
                                                         'segundos': round(i.duration), 'falas': fs}, ensure_ascii=False, indent=0), encoding='utf-8')
            print(k, i.language, len(fs), 'falas', flush=True)
        except Exception as e:
            print('FALHOU', k, type(e).__name__, str(e)[:150], flush=True)


def tempo(s):
    ms = round(s * 1000)
    return f'{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}'


def montar():
    ok, avisos, alto = 0, [], le(AQUI / 'trailers_no_alto.json') or []
    for k, v in alvos():
        f, t = le(FALAS / f'{k}.json'), le(TRAD / f'{k}.json')
        if not f or not t:
            continue
        nums = {str(x['n']) for x in f['falas']}
        if set(t['falas']) != nums:
            avisos.append(f"{k}: números diferentes {sorted(set(t['falas']) ^ nums)[:5]}")
            continue
        tx = {int(n): s.strip() for n, s in t['falas'].items() if s and s.strip()}
        fs = []
        for x in f['falas']:
            if tx.get(x['n']) == '<' and fs:  # texto já está na fala anterior: só estica o tempo
                fs[-1]['ate'] = x['ate']
            elif tx.get(x['n'], '<') != '<':
                fs.append(dict(x))
        if not fs:
            continue
        out = []
        for i, x in enumerate(fs):
            s = tx[x['n']]
            fim = max(x['ate'], x['de'] + min(max(1.1, len(s) / 17), 6))  # tempo de leitura
            if i + 1 < len(fs):
                fim = max(min(fim, fs[i + 1]['de'] - 0.05), min(x['de'] + 0.4, fs[i + 1]['de'] - 0.01))
            if len(s) > 42:
                meio = min((m.start() for m in re.finditer(' ', s)), key=lambda p: abs(p - len(s) / 2))
                s = s[:meio] + '\n' + s[meio + 1:]
            if len(s) > 88 or re.search(r', e |—', s):
                avisos.append(f"{k} {x['n']}: {s!r}")
            topo = '{\\an8}' if k in alto else ''
            out.append(f"{i + 1}\n{tempo(x['de'])} --> {tempo(fim)}\n{topo}{s}\n")
        v.with_suffix('.srt').write_text('\n'.join(out), encoding='utf-8-sig')
        ok += 1
    print('legendas gravadas:', ok)
    print('\n'.join(avisos))


if __name__ == '__main__':
    cmd = {f.__name__: f for f in (links, registrar, transcrever, montar)}
    if len(sys.argv) < 2 or sys.argv[1] not in cmd:
        sys.exit(__doc__)
    cmd[sys.argv[1]]()
