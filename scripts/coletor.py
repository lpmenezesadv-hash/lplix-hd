"""Coleta no TMDB, IMDb, Wikidata e Wikipédia.

A chave do TMDB é lida de %USERPROFILE%\\tmdb.txt; nunca é exibida.
Regras do TMDB: uso pessoal, crédito obrigatório, dados renovados em até 6 meses, sem uso dos textos por inteligência artificial.
"""
import csv, datetime as dt, gzip, hashlib, json, os, re, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests

from comum import AQUI, BASE as RAIZ, DISCO, TITULOS, VIDEO, grava
API = 'https://api.themoviedb.org/3'
IMG = 'https://image.tmdb.org/t/p/'
CREDITO = 'Este aplicativo usa o TMDB e as APIs do TMDB, mas não é endossado, certificado nem aprovado pelo TMDB.'
HOJE = dt.date.today()

tm = requests.Session()
tm.headers['Authorization'] = 'Bearer ' + (Path.home() / 'tmdb.txt').read_text(encoding='utf-8-sig').strip()
web = requests.Session()
web.headers['User-Agent'] = 'CatalogoPessoal/0.1'


def pega(s, url, **p):
    for i in range(4):
        r = s.get(url, params=p, timeout=40)
        if r.status_code in (429, 500, 502, 503):
            e = r.headers.get('Retry-After', '')
            time.sleep(min(int(e), 90) if e.isdigit() else 4 * (i + 1))
            continue
        r.raise_for_status()
        return r
    r.raise_for_status()


def notas_imdb(ids):
    """Notas do conjunto de dados oficial do IMDb (uso pessoal, não comercial)."""
    c = Path(tempfile.gettempdir()) / 'lplix_imdb_ratings.tsv.gz'
    if not c.exists() or time.time() - c.stat().st_mtime > 7 * 86400:
        c.write_bytes(pega(web, 'https://datasets.imdbws.com/title.ratings.tsv.gz').content)
    with gzip.open(c, 'rt', encoding='utf-8') as f:
        return {l['tconst']: {'nota': float(l['averageRating']), 'votos': int(l['numVotes'])}
                for l in csv.DictReader(f, delimiter='\t') if l['tconst'] in ids}


WIKI = AQUI / 'FONTES_WIKI'
VEZ = threading.Lock()  # Wikipédia e Wikidata: um pedido por vez


def wikidata_lote(ids):
    """Consulta muitos títulos de uma vez e guarda em FONTES_WIKI/wikidata.json."""
    c = WIKI / 'wikidata.json'
    tem = json.loads(c.read_text(encoding='utf-8')) if c.exists() else {}
    novos = sorted(i for i in set(ids) if i and i not in tem)
    for k in range(0, len(novos), 80):
        parte = novos[k:k + 80]
        q = '''SELECT ?imdb ?nota ?data ?rt ?pt ?en WHERE { VALUES ?imdb { %s } ?i wdt:P345 ?imdb.
          OPTIONAL { ?i wdt:P1258 ?rt }
          OPTIONAL { ?pt schema:about ?i; schema:isPartOf <https://pt.wikipedia.org/> }
          OPTIONAL { ?en schema:about ?i; schema:isPartOf <https://en.wikipedia.org/> }
          OPTIONAL { ?i p:P444 ?s. ?s ps:P444 ?nota; pq:P447 wd:Q105584. OPTIONAL { ?s pq:P585 ?data } } }''' % ' '.join(f'"{i}"' for i in parte)
        with VEZ:
            r = pega(web, 'https://query.wikidata.org/sparql', query=q, format='json').json()['results']['bindings']
        for i in parte:
            tem[i] = {'rt': None, 'pt': None, 'en': None, 'notas': []}
        for l in r:
            v = {a: b['value'] for a, b in l.items()}
            t = tem[v['imdb']]
            for a in ('rt', 'pt', 'en'):
                t[a] = t[a] or v.get(a)
            if v.get('nota', '').strip().endswith('%'):
                t['notas'].append([(v.get('data') or '')[:10], v['nota'].replace(' ', '')])
        grava(c, json.dumps(tem, ensure_ascii=False, indent=1))
    return tem


def wikidata(imdb):
    """Rotten Tomatoes (com a data da medição) e página da Wikipédia, pelo Wikidata."""
    t = wikidata_lote([imdb])[imdb]
    out = {'critica': None, 'medido_em': None, 'link': f"https://www.rottentomatoes.com/{t['rt']}" if t['rt'] else None}
    if t['notas']:
        d, n = max(t['notas'])
        out.update(critica=n, medido_em=d or None)
    return out, t['pt']


def extrato(link):
    """Texto do artigo da Wikipédia, guardado em disco para não pedir duas vezes."""
    lg, t = link.split('/')[2].split('.')[0], requests.utils.unquote(link.rsplit('/', 1)[1])
    c = WIKI / 'artigos' / f"{lg}-{hashlib.md5(link.encode()).hexdigest()[:12]}.txt"
    if not c.exists():
        with VEZ:
            time.sleep(6.7)  # limite da Wikimedia sem identificação: 10 pedidos por minuto
            p = pega(web, f'https://{lg}.wikipedia.org/w/api.php', action='query', format='json', prop='extracts',
                     explaintext=1, titles=t, redirects=1, maxlag=5).json()['query']['pages']
        grava(c, next(iter(p.values())).get('extract', ''))
    return c.read_text(encoding='utf-8')


def enredo(link):
    """Enredo da Wikipédia em português (licença CC BY-SA). Pode revelar o final."""
    if not link:
        return None
    x = extrato(link)
    m = re.search(r'\n== *(Enredo|Sinopse|História|Trama|Resumo)[^=\n]*==\n(.+?)(?=\n== |\Z)', x, re.S)
    if not m or len(m[2].strip()) < 120:
        return None
    return {'texto': re.sub(r'\n{2,}', '\n\n', re.sub(r'\n=+ *(.+?) *=+\n', r'\n\1\n', m[2])).strip(),
            'fonte': link, 'licenca': 'CC BY-SA', 'pode_revelar_o_final': True}


def coleta(t):
    tipo, base = t['tipo'], None
    busca = [] if t.get('tmdb') else pega(tm, f'{API}/search/{tipo}', query=t['busca'], language='pt-BR',
                 **{'year' if tipo == 'movie' else 'first_air_date_year': t['ano']}).json()['results']
    data = 'release_date' if tipo == 'movie' else 'first_air_date'
    certos = [r for r in busca if (r.get(data) or '')[:4] == str(t['ano'])]
    if t.get('tmdb'):  # já identificado
        certos = [{'id': t['tmdb']}]
    if not certos:
        raise LookupError('não identificado com segurança no TMDB')
    elenco = 'credits' if tipo == 'movie' else 'aggregate_credits'
    d = pega(tm, f'{API}/{tipo}/{certos[0]["id"]}', language='pt-BR', include_image_language='pt,en,null',
             append_to_response=f'{elenco},external_ids,images,keywords,'
             + ('release_dates' if tipo == 'movie' else 'content_ratings')).json()
    cred = d[elenco]
    equipe = {}
    for p in cred['crew']:
        for j in ([p['job']] if tipo == 'movie' else [x['job'] for x in p['jobs']]):
            if p['name'] not in equipe.setdefault(j, []):
                equipe[j].append(p['name'])
    if tipo == 'movie':
        cl = [x['certification'] for c in d['release_dates']['results'] if c['iso_3166_1'] == 'BR'
              for x in c['release_dates'] if x['certification']]
    else:
        cl = [c['rating'] for c in d['content_ratings']['results'] if c['iso_3166_1'] == 'BR' and c['rating']]
    imdb = d['external_ids'].get('imdb_id')
    rt, wiki = wikidata(imdb) if imdb and not t.get('rapido') else (None, None)
    pt = [p for p in d['images']['posters'] if p['iso_639_1'] == 'pt']
    capa = pt[0]['file_path'] if pt else d.get('poster_path')
    ficha = {
        'titulo': d.get('title') or d.get('name'), 'titulo_original': d.get('original_title') or d.get('original_name'),
        'tipo': t['categoria'], 'ano': t['ano'], 'estreia': d.get(data), 'frase': d.get('tagline') or None,
        'sinopse': d.get('overview') or None, 'enredo_completo': enredo(wiki),
        'generos': [g['name'] for g in d['genres']], 'paises': [p['name'] for p in d['production_countries']],
        'idioma_original': d.get('original_language'), 'duracao_min': d.get('runtime') or None,
        'classificacao_br': cl[0] if cl else None,
        'avaliacoes': {'tmdb': {'nota': round(d['vote_average'], 1), 'votos': d['vote_count']},
                       'imdb': None, 'rotten_tomatoes': rt},
        'criacao': [p['name'] for p in d.get('created_by', [])], 'equipe': equipe,
        'elenco': [{'nome': p['name'], 'personagem': p.get('character') or ', '.join(r['character'] for r in p.get('roles', [])[:2])}
                   for p in cred['cast'][:25]],
        'produtoras': [p['name'] for p in d['production_companies']], 'emissoras': [n['name'] for n in d.get('networks', [])],
        'orcamento_usd': d.get('budget') or None, 'bilheteria_usd': d.get('revenue') or None,
        'palavras_chave': [k['name'] for k in d['keywords'].get('keywords', d['keywords'].get('results', []))],
        'ids': {'tmdb': d['id'], 'imdb': imdb}, 'videos': [],
        'coletado_em': HOJE.isoformat(), 'renovar_ate': (HOJE + dt.timedelta(days=175)).isoformat(), 'credito': CREDITO}
    if tipo == 'tv':
        ficha['temporadas'] = [{'numero': s['season_number'], 'nome': s['name'], 'episodios': [
            {'numero': e['episode_number'], 'titulo': e['name'], 'sinopse': e['overview'] or None, 'minutos': e.get('runtime'),
             'exibido': e['air_date']} for e in pega(tm, f'{API}/tv/{d["id"]}/season/{s["season_number"]}', language='pt-BR').json()['episodes']]}
            for s in d['seasons'] if s['season_number'] > 0]
    imagens = {'capa.jpg': pega(web, f'{IMG}w780{capa}').content if capa else None,
               'fundo.jpg': pega(web, f'{IMG}w1280{d["backdrop_path"]}').content if d.get('backdrop_path') else None}
    return t, ficha, imagens


def salva(t, f, imagens, p=None):
    for n, b in imagens.items():
        if b:
            grava(p / n, b)
    velha = p / 'ficha.json'
    if velha.exists():  # conserva o que veio depois da coleta
        f['trailer'] = json.loads(velha.read_text(encoding='utf-8')).get('trailer')
    grava(velha, json.dumps(f, ensure_ascii=False, indent=1))
    s = f"{f['titulo']} ({f['ano']})\n\n{f['sinopse'] or 'Sinopse em português não disponível no TMDB.'}\n\nFonte: TMDB\n"
    if f['enredo_completo']:
        s += f"\n\nENREDO COMPLETO (pode revelar o final)\n\n{f['enredo_completo']['texto']}\n\nFonte: Wikipédia, CC BY-SA, {f['enredo_completo']['fonte']}\n"
    grava(p / 'sinopse.txt', s)
