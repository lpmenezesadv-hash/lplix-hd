"""Etapa 5. Fichas, capas, notas, Wikipédia e entrega em <título>/LPLIX/.

python -B fichas.py J: dados      TMDB, IMDb, Rotten e enredo da Wikipédia -> estado/titulos/<chave>/
python -B fichas.py J: fontes     artigos da Wikipédia para os redatores -> FONTES_WIKI/<chave>.txt (10 pedidos por minuto)
python -B fichas.py J: validar    confere TEXTOS/<chave>.json contra o CONTRATO.md
python -B fichas.py J: entregar   copia tudo para o HD (só depois de organizar)
Os textos do TMDB passam de arquivo para arquivo: não abrir ficha.json nem sinopse.txt numa conversa ou agente.
"""
import shutil
from concurrent.futures import ThreadPoolExecutor
from comum import *
from coletor import API, WIKI, coleta, enredo, extrato, notas_imdb, pega, salva, tm, wikidata, wikidata_lote

TEXTOS = AQUI / 'TEXTOS'
OUTROS = Path(os.environ.get('LPLIX_TEXTOS') or AQUI.parent / 'TEXTOS')  # opcional: textos já escritos para outros HDs
CATEG = {'Filmes': 'Filmes', 'Séries': 'Séries', 'DESENHOS': 'Desenhos'}


class Tudo:
    def __contains__(self, _):
        return True


def dados():
    P, ps = [t for t in do_plano() if not (TITULOS / t['chave'] / 'sinopse.txt').exists()], Prazo()
    notas = notas_imdb(Tudo()) if P else {}

    def um(t):
        if ps.acabou():
            return t, 'prazo'
        for _ in range(3):
            try:
                _, f, img = coleta({'busca': t['titulo'], 'tmdb': t['tmdb'], 'tipo': t['tipo_tmdb'], 'ano': t['ano'], 'categoria': CATEG[t['tipo']], 'pasta': None, 'rapido': True})
                f['titulo'], f['genero_pasta'] = t['titulo'], t['genero']
                f['avaliacoes']['imdb'] = notas.get(f['ids']['imdb'])
                salva({}, f, img, TITULOS / t['chave'])
                return t, None
            except Exception as e:
                erro = f'{type(e).__name__}: {str(e)[:120]}'
        return t, erro
    with ThreadPoolExecutor(8) as x:
        ruins = [(t['titulo'], e) for t, e in x.map(um, P) if e]
    feitos = [t for t in do_plano() if (TITULOS / t['chave'] / 'ficha.json').exists()]
    F = {t['chave']: le(TITULOS / t['chave'] / 'ficha.json') for t in feitos}
    wikidata_lote(f['ids']['imdb'] for f in F.values())
    for k, f in F.items():
        if ps.acabou():
            break
        im = f['ids']['imdb']
        if im and 'wiki_lida' not in f:
            try:
                rt, link = wikidata(im)
                f['avaliacoes']['rotten_tomatoes'], f['enredo_completo'], f['wiki_lida'] = rt, enredo(link), True
                salva({}, f, {}, TITULOS / k)
            except Exception as e:
                ruins.append((f['titulo'], type(e).__name__))
    print(len(feitos), 'fichas; sem capa:', [t['titulo'] for t in feitos if not (TITULOS / t['chave'] / 'capa.jpg').exists()], '| falhas:', ruins)
    print('faltam', sum(not (TITULOS / t['chave'] / 'ficha.json').exists() or bool(F[t['chave']]['ids']['imdb']) and 'wiki_lida' not in F[t['chave']] for t in do_plano()))


def pronto(k):
    """textos.json deste HD ou o já escrito para outro."""
    return next((p for p in (TEXTOS / f'{k}.json', OUTROS / f'{k}.json') if p.exists()), None)


def fontes():
    ps = Prazo()
    P = [t for t in do_plano() if not pronto(t['chave']) and not (WIKI / f"{t['chave']}.txt").exists()]
    ids = {t['chave']: (le(TITULOS / t['chave'] / 'ficha.json').get('ids') or {}).get('imdb') for t in P}
    wd = wikidata_lote(ids.values())
    corta = r'\n== *(References|Referências|External links|Ligações externas|See also|Ver também|Notes|Notas|Further reading|Bibliography|Bibliografia|Sources|Home media|Soundtrack|Track listing|Trilha sonora)[^\n]*==.*?(?=\n== [^=]|\Z)'
    for t in P:
        w = wd.get(ids[t['chave']]) or {}
        link = w.get('en') or w.get('pt')
        if ps.acabou():
            break
        if not link:
            print('sem artigo:', t['chave'], t['titulo'])
            continue
        try:
            a = re.sub(r'\n{3,}', '\n\n', re.sub(corta, '', extrato(link), flags=re.S)).strip()[:24000]
            grava(WIKI / f"{t['chave']}.txt", f"TÍTULO: {t['titulo']} | {t['original']} | {t['ano']} | gênero no LPLIX: {t['genero']}\n\n##### WIKIPEDIA {link}\n\n{a}")
        except Exception as e:
            print('falhou', t['chave'], type(e).__name__)
    falta = [t['chave'] for t in do_plano() if not pronto(t['chave']) and (WIKI / f"{t['chave']}.txt").exists()]
    print('já escritos:', sum(bool(pronto(t['chave'])) for t in do_plano()), '| prontos para redigir:', len(falta), *falta)


def validar():
    import validar_textos as m
    fs = sorted(TEXTOS.glob('*.json'))
    ruins = [(f.stem, e) for f in fs if (e := m.erros(f))]
    print(len(fs), 'textos;', len(ruins), 'com problema')
    for k, e in ruins:
        print(k, '|', '; '.join(e))


def copia(de, para):
    if not de.exists() or para.exists() and para.stat().st_size == de.stat().st_size and (de.suffix in ('.mp4', '.jpg') or para.read_bytes() == de.read_bytes()):
        return 0
    para.parent.mkdir(parents=True, exist_ok=True)
    t = para.with_name(para.name + '.parcial')
    shutil.copyfile(de, t)
    t.replace(para)
    return 1


def entregar():
    from organizar import casa
    T, inv = trava(), {v['p']: v for v in le(AQUI / 'inventario.json')['videos']}
    n, ruins = {'titulos': 0, 'copiados': 0, 'trailers': 0, 'textos': 0}, []
    for t in do_plano():
        de, pasta = TITULOS / t['chave'], DISCO / casa(t)
        f = le(de / 'ficha.json')
        if not f or not pasta.is_dir():
            ruins.append(f"{t['titulo']}: " + ('sem ficha' if pasta.is_dir() else 'ainda não organizado'))
            continue
        eps = {(s['numero'], e['numero']): e['titulo'] for s in f.get('temporadas') or [] for e in s['episodios']}
        f['videos'] = []
        for v in sorted(t['videos'], key=lambda v: (v.get('temporada') or 99, v.get('episodio') or 0, natural(v['p']))):
            i, p = inv[v['p']], DISCO / v['p']
            if not p.exists():
                ruins.append(f"falta {v['p']}")
                continue
            d = {'arquivo': p.relative_to(BASE).as_posix(), 'mb': round(i['bytes'] / 2**20), 'segundos': i['segundos'], 'video': i.get('video'), 'largura': i.get('largura'),
                 'altura': i.get('altura'), 'audios': i['audios'], 'legendas_internas': [x[0] for x in i['internas']], 'legenda_srt': bool(ativa(p))}
            if t['tipo_tmdb'] == 'tv':
                d.update(temporada=v.get('temporada'), episodio=v.get('episodio'), rotulo=eps.get((v.get('temporada'), v.get('episodio'))) or p.stem)
                if v.get('episodio_fim'):
                    d['episodio_fim'] = v['episodio_fim']
            f['videos'].append(d)
        para = pasta / 'LPLIX'

        def trailer(b):
            j = le(de / f'{b}.json')
            n['copiados'] += copia(de / f'{b}.mp4', para / f'{b}.mp4') + copia(de / f'{b}.srt', para / f'{b}.srt')
            if not j or not (para / f'{b}.mp4').exists():
                return None
            n['trailers'] += 1
            leg = f'{b}.srt' if (para / f'{b}.srt').exists() else None
            return {'arquivo': f'{b}.mp4', 'fonte': j['fonte'], 'idioma': 'original com legenda em português' if leg and 'original' in j['idioma'] else j['idioma'], 'altura': j['altura'], 'legenda': leg}
        f['trailer'] = trailer('trailer')
        for s in f.get('temporadas') or []:
            s['trailer'] = trailer(f"trailer-t{s['numero']:02}")
        n['copiados'] += sum(copia(de / x, para / x) for x in ('capa.jpg', 'fundo.jpg', 'sinopse.txt'))
        if pronto(t['chave']):
            n['copiados'] += copia(pronto(t['chave']), para / 'textos.json')
            n['textos'] += 1
        s = json.dumps(f, ensure_ascii=False, indent=1)
        if not (para / 'ficha.json').exists() or (para / 'ficha.json').read_text(encoding='utf-8') != s:
            grava(para / 'ficha.json', s)
        n['titulos'] += 1
    print(n, '\nproblemas:', *ruins, sep='\n   ')


if __name__ == '__main__':
    cmd = {f.__name__: f for f in (dados, fontes, validar, entregar)}
    if len(sys.argv) < 2 or sys.argv[1] not in cmd:
        sys.exit(__doc__)
    cmd[sys.argv[1]]()
