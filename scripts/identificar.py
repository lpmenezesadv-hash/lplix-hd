"""Etapa 2. Descobre o que é cada vídeo e monta plano.json. Não altera nada no HD.

python -B identificar.py J: [--limite 20]
O que não tiver certeza sai como "duvida" e nunca é movido. Para resolver, escreva revisao.json na pasta de estado:
  {"<grupo>": {"tmdb": "movie/123", "genero": "Terror"}}            confirma ou corrige
  {"<grupo>": {"tmdb": "tv/45", "tipo": "DESENHOS", "ordem": true}}  episódios numerados na ordem dos arquivos
  {"<grupo>": {"ignorar": "show"}}                                   não é filme nem série: fica onde está
e rode de novo. "tipo" é Filmes, Séries ou DESENHOS.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from comum import *
from coletor import API, pega, tm

LIXO = re.compile(r'\b(1080p?|720p?|2160p?|480p?|4k|b[dr]rip|bluray|blu ray|webrip|web dl|web|hdtv|hdrip|dvdrip|dvdscr|dvd|r5|xvid|divx|x26[45]|h ?26[45]|hevc|'
                  r'dual|dublado|legendado|dual audio|aac|ac3|dts|5 1|extended|remastered|unrated|directors cut|repack|proper|yts|yify|rarbg|www|by|baixar|completo|'
                  r'download|torrent|full|hd|tri audio|nacional|multi)\b.*', re.I)
EPIS = re.compile(r'\bS(\d{1,2})[ ._-]*E(\d{1,3})(?:[ ._-]*(?:E|-)(\d{1,3}))?\b|\b(\d{1,2})x(\d{2,3})\b|\bT(\d{1,2})[ ._-]*E(?:p)?(\d{1,3})\b', re.I)
TEMP = re.compile(r'\b(?:temporada|temp|season|s)[ ._-]*0?(\d{1,2})\b|\b(\d{1,2})[ªa°]?[ ._-]*temporada\b', re.I)
SOEP = re.compile(r'\b(?:ep|epis[óo]dio|episode|cap[íi]tulo)[ ._-]*(\d{1,3})\b|^(\d{1,3})\b(?! ?(?:mil|dias|anos))|[ -](\d{1,3})$', re.I)
PARTE = re.compile(r'[ ._(-]*\b(?:cd|disco|disc|parte|part)[ ._-]*(\d)\b\)?', re.I)
ORDEM = [(99, 'Documentário'), (37, 'Faroeste'), (10752, 'Guerra'), (27, 'Terror'), (36, 'Épico e Histórico'), (878, 'Ficção Científica'), (14, 'Fantasia'),
         (80, 'Policial'), (10751, 'Infantil e Família'), (28, 'Ação'), (12, 'Aventura'), (9648, 'Suspense'), (53, 'Suspense'), (35, 'Comédia'), (10749, 'Romance'),
         (18, 'Drama'), (10402, 'Documentário'), (10759, 'Ação'), (10765, 'Ficção Científica'), (10768, 'Guerra'), (10762, 'Infantil e Família')]


def pista(s):
    """(título, ano) a partir de um nome de arquivo ou pasta."""
    s = re.sub(r'\[[^\]]*\]|\{[^}]*\}', ' ', s)
    s = re.sub(r'(?i)\b(?:www[. ])?[\w-]+\.(?:com|net|org|biz|info|to)(?:\.br)?\b', ' ', s)
    s = re.sub(r'[._]+', ' ', s)
    anos = [m for m in re.finditer(r'(?<!\d)(19[0-9]{2}|20[0-4]\d)(?!\d)', s) if m.start() > 0]
    ano = None
    if anos:
        m = anos[-1]
        ano, s = int(m[1]), s[:m.start()]
    s = LIXO.sub('', PARTE.sub(' ', s))
    s = re.sub(r'^(?:ok|a4|filme)\s*[-!]+\s*', '', re.sub(r'[()\[\]+]', ' ', s).strip(), flags=re.I)
    return re.sub(r'\s+', ' ', s).strip(' -,'), ano


def busca(tipo, q, ano):
    k = {'year' if tipo == 'movie' else 'first_air_date_year': ano} if ano else {}
    data = 'release_date' if tipo == 'movie' else 'first_air_date'
    for p in ([k, {}] if k else [{}]):
        r = [m for m in pega(tm, f'{API}/search/{tipo}', query=q, language='pt-BR', **p).json()['results'] if m.get(data)]
        r = [m for m in r if not ano or abs(int(m[data][:4]) - ano) <= 1]
        if r:
            return r[:6]
    return []


def igual(a, b):
    a, b = norm(a), norm(b)
    return SequenceMatcher(None, a, b).ratio() if a and b else 0


def descobre(tipo, pistas, minutos):
    """Melhor candidato: nome parecido, ano e duração batendo. Devolve (detalhes, dúvida)."""
    notas = {}
    for q, ano in pistas:
        if len(norm(q)) < 2:
            continue
        partes = [q] + [x.strip() for x in re.split(r' - | aka ', q) if len(x.strip()) > 3 and x.strip() != q]
        for qq in dict.fromkeys(partes):
            for n, m in enumerate(busca(tipo, qq, ano)):
                nome = max(igual(qq, m.get(c)) for c in ('title', 'original_title', 'name', 'original_name'))
                data = (m.get('release_date') or m.get('first_air_date'))[:4]
                s = nome * 3 + (1.2 if ano and int(data) == ano else .7 if ano else 0) - n * .08 + min(m['vote_count'], 2000) / 4000
                if s > notas.get(m['id'], (0,))[0]:
                    notas[m['id']] = (s, nome, ano, qq)
        if notas and max(notas.values())[0] > 4:
            break
    if not notas:
        return None, 'não achado no TMDB'
    opcoes = []
    for i in sorted(notas, key=notas.get, reverse=True)[:3]:
        d = pega(tm, f'{API}/{tipo}/{i}', language='pt-BR').json()
        of = d.get('runtime') or 0
        bate = bool(of and minutos and abs(minutos - of) <= max(7, of * .08))
        opcoes.append((notas[i][0] + bate * 1.5, bate, notas[i][1], notas[i][2], of, d, notas[i][3]))
        if bate and notas[i][1] > .9:
            break
    _, bate, nome, ano, of, d, qq = max(opcoes, key=lambda o: o[0])
    if tipo == 'tv':
        return d, None if nome >= .85 else 'nome da série diferente'
    num = re.search(r' (\d|ii|iii|iv|v|vi)$', norm(qq))  # "Rocky 3" não pode virar "Rocky"
    romano = dict(zip('123456', ('i', 'ii', 'iii', 'iv', 'v', 'vi')))
    iguais = {num[1], romano.get(num[1]), {v: k for k, v in romano.items()}.get(num[1])} if num else set()
    if num and '1' not in iguais and tipo == 'movie' and not iguais & set(norm(d['title']).split() + norm(d['original_title']).split()):
        return d, f'o nome do arquivo tem o número {num[1]}, o título não'
    if bate and (nome >= .8 and ano or nome >= .95):
        return d, None
    if not bate and of:
        return d, f'duração diferente: arquivo {round(minutos)} min, oficial {of} min'
    return d, 'nome parecido, mas sem certeza' if nome < .8 else 'sem ano no nome' if not ano else 'sem duração oficial'


def agrupa(vs):
    """Junta partes de filme e episódios de série. Chave do grupo = caminho que o Claude usa na revisão."""
    g, por_pasta = defaultdict(list), defaultdict(list)
    for v in vs:
        por_pasta[os.path.dirname(v['p'])].append(v)
    for pasta, itens in por_pasta.items():
        curtos = [v for v in itens if 0 < v['segundos'] < 3900]
        numerados = [v for v in itens if SOEP.search(re.sub(r'[._]', ' ', Path(v['p']).stem))]
        fabrica = len(itens) >= 4 and len(curtos) >= .8 * len(itens)  # vários vídeos curtos na mesma pasta
        for v in itens:
            nome = Path(v['p']).stem
            m = EPIS.search(nome)
            partes = pasta.split('/')
            t = next((TEMP.search(x) for x in reversed(partes) if TEMP.search(x)), None)
            if m or fabrica or (t and v in numerados):
                if m:
                    n = [int(x) for x in m.groups() if x]
                    v['temporada'], v['episodio'] = n[0], n[1]
                    if len(n) > 2:
                        v['episodio_fim'] = n[2]
                    serie = re.sub(r'[ ._-]+$', '', nome[:m.start()])
                else:
                    e = SOEP.search(re.sub(r'[._]', ' ', nome))
                    v['temporada'] = int(next(x for x in t.groups() if x)) if t else 1
                    v['episodio'] = int(next(x for x in e.groups() if x)) if e else None
                    serie = ''
                sobe = [x for x in partes if not re.fullmatch(r'(?i)\W*(?:\d+[ªa°]?\W*)?(?:temporada|temp|season|s)\W*\d*\W*', x)]
                serie = pista(serie)[0] or pista(re.split(TEMP, sobe[-1])[0] if sobe else '')[0]
                g['série|' + (norm(serie) or pasta)].append((v, serie, sobe))
            elif PARTE.search(nome):
                g['filme|' + pasta + '/' + PARTE.sub('', nome).strip()].append((v, None, None))
            else:
                g['filme|' + v['p']].append((v, None, None))
    return g


def um(x):
    chave, itens = x
    rev, vs = REV.get(chave, {}), sorted((i[0] for i in itens), key=lambda v: natural(v['p']))
    serie = chave.startswith('série|')
    t = {'grupo': chave, 'situacao': 'duvida', 'videos': [{k: v.get(k) for k in ('p', 'segundos', 'temporada', 'episodio', 'episodio_fim') if v.get(k) is not None} for v in vs]}
    if rev.get('ignorar'):
        return {**t, 'situacao': 'ignorar', 'motivo': rev['ignorar']}
    minutos = sum(v['segundos'] for v in vs) / 60
    duvida = None
    try:
        if rev.get('tmdb') or FICHA.get(vs[0]['p']):
            tipo, i = (rev.get('tmdb') or FICHA[vs[0]['p']]['tmdb']).split('/')
            d = pega(tm, f'{API}/{tipo}/{i}', language='pt-BR').json()
        else:
            tipo = 'tv' if serie else 'movie'
            if serie:
                ps = list(dict.fromkeys([(itens[0][1], None)] + [pista(p) for p in reversed(itens[0][2])][:2]))
            else:
                partes = vs[0]['p'].split('/')
                ps = [pista(Path(partes[-1]).stem)] + [pista(p) for p in reversed(partes[-3:-1])]
                ps = list(dict.fromkeys(sorted(ps, key=lambda q: not q[1])))
            d, duvida = descobre(tipo, ps, minutos)
            if not d:
                return {**t, 'motivo': duvida, 'pistas': ps}
    except Exception as e:
        return {**t, 'motivo': f'falha na consulta: {type(e).__name__}'}
    ids = {g['id'] for g in d.get('genres', [])}
    data = d.get('release_date') or d.get('first_air_date') or ''
    ja = FICHA.get(vs[0]['p']) or {}
    t.update(chave=f"{tipo}-{d['id']}", tmdb=d['id'], tipo_tmdb=tipo, titulo=rev.get('titulo') or ja.get('titulo') or d.get('title') or d.get('name'),
             original=d.get('original_title') or d.get('original_name'), ano=int(rev.get('ano') or ja.get('ano') or data[:4] or 0),
             tipo=rev.get('tipo') or ja.get('tipo') or ('DESENHOS' if 16 in ids else 'Séries' if tipo == 'tv' else 'Filmes'),
             genero=rev.get('genero') or ja.get('genero') or next((n for i, n in ORDEM if i in ids), 'Drama'), min_oficial=d.get('runtime') or 0,
             minutos=round(minutos), legendar=not any(x in v['p'].lower() for v in vs for x in CFG['sem_legenda']))
    if t['genero'] not in GENEROS:
        duvida = f"gênero fora da lista: {t['genero']}"
    if tipo == 'tv':
        if rev.get('ordem'):
            corrido = [(s['season_number'], e + 1) for s in d['seasons'] if s['season_number'] > 0 for e in range(s['episode_count'])]
            for v, (s, e) in zip(t['videos'], corrido):
                v['temporada'], v['episodio'] = s, e
        rep = [k for k, n in Counter((v.get('temporada'), v.get('episodio')) for v in t['videos']).items() if n > 1]
        if any(v.get('episodio') is None for v in t['videos']) and len(t['videos']) > 1:
            duvida = duvida or 'episódio sem número'
        elif rep:
            duvida = duvida or f'episódio repetido: {rep[:3]}'
    if not all(v['segundos'] for v in vs):
        duvida = duvida or 'vídeo não abre'
    t['situacao'], t['motivo'] = ('duvida', duvida) if duvida else ('ok', 'revisado' if rev else 'já organizado' if ja else '')
    return t


if __name__ == '__main__':
    REV, inv = le(AQUI / 'revisao.json'), le(AQUI / 'inventario.json')
    if not inv:
        sys.exit('Falta o inventário (etapa 1).')
    FICHA = {}  # títulos que já estão no formato do LPLIX
    for f in BASE.glob('*/*/*/LPLIX/ficha.json') if BASE.exists() else []:
        j = le(f)
        cat = f.parents[3].name
        for v in j.get('videos', []):
            a = rel(BASE / v['arquivo'])
            FICHA[a] = {'tmdb': ('movie' if cat == 'Filmes' and not j.get('temporadas') or cat == 'DESENHOS' and not j.get('temporadas') else 'tv') + f"/{j['ids']['tmdb']}",
                        'titulo': j['titulo'], 'ano': j['ano'], 'tipo': cat, 'genero': f.parents[2].name}
    velhos = [{**t, 'motivo': 'já organizado'} for t in plano() if t['situacao'] == 'ok' and all(v['p'] in FICHA for v in t['videos'])]
    grupos = list(agrupa([v for v in inv['videos'] if v['p'] not in FICHA]).items())
    limite = int(opcao('limite', 0))
    if limite:
        grupos = grupos[:limite]
    with ThreadPoolExecutor(6) as x:
        P = list(x.map(um, grupos))
    # duas versões do mesmo filme, ou filme que já está organizado: decisão do dono
    vistos = defaultdict(list)
    for t in P:
        if t['situacao'] == 'ok':
            vistos[t['chave']].append(t)
    prontos = {('movie-' if x['tmdb'].startswith('movie') else 'tv-') + x['tmdb'].split('/')[1] for x in FICHA.values()}
    for k, ts in vistos.items():
        if len(ts) > 1 or k in prontos:
            for t in ts:
                t.update(situacao='duas versões', motivo='já existe organizado neste HD' if k in prontos else f'{len(ts)} cópias do mesmo título')
    grava(AQUI / 'plano.json', velhos + P)
    n = Counter(t['situacao'] for t in P)
    print(dict(n), '|', len(FICHA), 'vídeos já organizados, sem mudança')
    print('por tipo e gênero:', dict(Counter(f"{t['tipo']}/{t['genero']}" for t in P if t['situacao'] == 'ok')))
    print('\nCONFERIR OS CERTOS (título | gênero):')
    for t in P:
        if t['situacao'] == 'ok':
            print(f"  {t['titulo']} ({t['ano']}) | {t['original']} | {t['tipo']}/{t['genero']} | {len(t['videos'])} arq | {t['videos'][0]['p'][-70:]}")
    print('\nDECIDIR (escreva em revisao.json pela chave do grupo):')
    for t in P:
        if t['situacao'] not in ('ok', 'ignorar'):
            print(f"  [{t['situacao']}] {t['grupo']}\n      {t.get('motivo')} | palpite: {t.get('titulo')} ({t.get('ano')}) {t.get('chave')} | {len(t['videos'])} arq, {t.get('minutos', '?')} min")
