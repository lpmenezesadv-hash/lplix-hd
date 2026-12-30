"""Etapa 4A. Acha e baixa legendas pela API oficial do OpenSubtitles.com. Cada pessoa usa a própria chave e conta.

python -B legendas_api.py J: buscar [--refazer]   candidatas de cada vídeo de falta_baixar.json (não baixa)
python -B legendas_api.py J: baixar               baixa a melhor de cada um e anota em baixadas.json
Depois: legendas.py J: instalar. Se uma legenda for recusada (idioma ou sincronia), rodar "baixar" de novo pega a próxima, até 3 por vídeo.

Ordem: 1. português do Brasil; 2. português de Portugal (depois adaptar); 3. a mais bem avaliada em inglês, espanhol, francês,
italiano ou alemão (depois traduzir). A nota leva em conta o número de votos: um único voto 10 não vence cem votos 9.
Credenciais: %USERPROFILE%\\opensubtitles.json com {"api_key": "...", "usuario": "...", "senha": "..."} ou as variáveis
OPENSUBTITLES_API_KEY, OPENSUBTITLES_USUARIO e OPENSUBTITLES_SENHA. Nunca são exibidas nem gravadas em outro lugar.
"""
import struct
from urllib.parse import urlparse
import requests
from comum import *

API = 'https://api.opensubtitles.com/api/v1'
AGENTE = 'LPLIX v1.1'
CAND, BAIXADAS, PASTA_LEG = AQUI / 'legendas_candidatas.json', AQUI / 'baixadas.json', AQUI / 'baixadas'
NIVEIS = (('pt-br',), ('pt-pt',), ('de', 'en', 'es', 'fr', 'it'))
MARCAS = re.compile(r'\b(bluray|blu ray|brrip|bdrip|web ?dl|webrip|web|hdtv|dvdrip|dvd|remux|extended|unrated|remastered|directors cut|theatrical|720p|1080p|2160p)\b')
MAXIMO = 3


class Parar(Exception):
    """Limite do dia, credencial recusada ou serviço fora do ar: não insistir."""


def credenciais():
    c, v = le(Path.home() / 'opensubtitles.json'), os.environ
    return tuple(v.get('OPENSUBTITLES_' + a) or c.get(b) for a, b in (('API_KEY', 'api_key'), ('USUARIO', 'usuario'), ('SENHA', 'senha')))


class Cliente:
    def __init__(self):
        self.chave, self.usuario, self.senha = credenciais()
        if not self.chave:
            raise Parar('falta a chave da API do OpenSubtitles (veja o começo deste arquivo).')
        self.s, self.base, self.ultima = requests.Session(), API, 0
        self.s.headers.update({'Api-Key': self.chave, 'User-Agent': AGENTE, 'Accept': 'application/json'})

    def pede(self, metodo, caminho, **k):
        for i in range(4):
            time.sleep(max(0, self.ultima + 1 - time.time()))  # um pedido por segundo
            self.ultima = time.time()
            r = self.s.request(metodo, self.base + caminho, timeout=40, **k)
            if r.status_code in (429, 500, 502, 503, 504):
                e = r.headers.get('Retry-After') or r.headers.get('ratelimit-reset') or ''
                time.sleep(min(int(e), 60) if e.isdigit() else 3 * (i + 1))
                continue
            if r.status_code in (401, 403):
                raise Parar(f'o OpenSubtitles recusou a credencial (erro {r.status_code}).')
            if r.status_code == 406:
                raise Parar('o limite diário de downloads acabou. Continue amanhã.')
            r.raise_for_status()
            return r.json()
        raise Parar(f'o OpenSubtitles não respondeu direito (erro {r.status_code}).')

    def entra(self):
        if self.usuario and self.senha:
            j = self.pede('POST', '/login', json={'username': self.usuario, 'password': self.senha})
            servidor = j.get('base_url') or 'api.opensubtitles.com'
            if servidor not in ('api.opensubtitles.com', 'vip-api.opensubtitles.com'):
                raise Parar('servidor inesperado na resposta do login.')
            self.base = f'https://{servidor}/api/v1'
            self.s.headers['Authorization'] = 'Bearer ' + j['token']


def hash_do_filme(p):
    """Impressão digital usada pelo OpenSubtitles: tamanho mais os primeiros e os últimos 64 KB."""
    n = p.stat().st_size
    if n < 131072:
        return None
    with open(p, 'rb') as f:
        a = f.read(65536)
        f.seek(-65536, 2)
        b = f.read(65536)
    return f"{(n + sum(struct.unpack('<8192Q', a)) + sum(struct.unpack('<8192Q', b))) & 0xFFFFFFFFFFFFFFFF:016x}"


def ponderada(a):
    """Nota de 0 a 10 puxada para 5 quando há poucos votos."""
    v = a.get('votes') or 0
    return ((a.get('ratings') or 0) * v + 5 * 5) / (v + 5)


def candidatas(resposta, f):
    """Só as que servem ao vídeo, da melhor para a pior."""
    nome, out = set(MARCAS.findall(norm(Path(f['video']).name))), []
    partes = f.get('partes') or 1
    for x in resposta:
        a = x.get('attributes') or {}
        fs = sorted(a.get('files') or [], key=lambda y: y.get('cd_number') or 1)
        if a.get('foreign_parts_only') or a.get('machine_translated') or a.get('ai_translated') or len(fs) != partes:
            continue
        fps = a.get('fps') or 0
        c = {'file_id': fs[(f.get('parte') or 1) - 1]['file_id'], 'idioma': (a.get('language') or '').lower(), 'versao': a.get('release') or '', 'hash': bool(a.get('moviehash_match')),
             'nota': round(ponderada(a), 2), 'votos': a.get('votes') or 0, 'downloads': a.get('download_count') or 0, 'surdos': bool(a.get('hearing_impaired')),
             'fps_igual': bool(fps and f.get('fps') and abs(fps - f['fps']) < .02), 'marcas': len(nome & set(MARCAS.findall(norm(a.get('release') or ''))))}
        out.append(c)
    if f.get('nivel') == 2:  # outro idioma: vale a avaliação; a versão do arquivo só desempata
        return sorted(out, key=lambda c: (-c['hash'], -c['nota'], -c['marcas'], -c['downloads']))
    return sorted(out, key=lambda c: (-c['hash'], -c['marcas'], -c['fps_igual'], c['surdos'], -c['nota'], -c['downloads']))


def consulta(f, linguas, h):
    if f.get('temporada'):
        q = {'parent_tmdb_id': f['tmdb'], 'season_number': f['temporada'], 'episode_number': f['episodio']}
    else:
        q = {'tmdb_id': f['tmdb']}
    q.update(languages=','.join(sorted(linguas)), foreign_parts_only='exclude', ai_translated='exclude')
    if h:
        q['moviehash'] = h
    return dict(sorted(q.items()))  # em ordem alfabética, como a API pede


def buscar():
    pronto, ps = {} if '--refazer' in sys.argv else le(CAND), Prazo()
    F = le(AQUI / 'falta_baixar.json', [])
    c = Cliente()
    for f in F:
        if f['video'] in pronto or ps.acabou():
            continue
        if not f.get('tmdb') or f.get('tipo_tmdb') == 'tv' and not (f.get('temporada') and f.get('episodio')):
            print('SEM IDENTIFICAÇÃO', f['titulo'], '|', Path(f['video']).name)
            continue
        vivo()
        try:
            h = hash_do_filme(DISCO / f['video'])
        except OSError:
            h = None
        achadas = []
        for nivel, linguas in enumerate(NIVEIS):
            if nivel == 2 and f['tem'].endswith('ao lado'):
                break  # já existe legenda em outro idioma ao lado do vídeo: basta traduzir
            achadas = candidatas(c.pede('GET', '/subtitles', params=consulta(f, linguas, h)).get('data') or [], {**f, 'nivel': nivel})
            if achadas:
                break
        pronto[f['video']] = achadas[:8]
        grava(CAND, pronto)
        m = achadas[0] if achadas else None
        print(f"{f['titulo']} ({f['ano']})", '|', f"{m['idioma']} | nota {m['nota']} com {m['votos']} votos | {m['downloads']} downloads | {m['versao'][:60]}" if m else 'NADA ACHADO', flush=True)
    r = [v[0]['idioma'] if v else 'nada' for k, v in pronto.items() if k in {f['video'] for f in F}]
    print('resumo:', {i: r.count(i) for i in sorted(set(r))})


def origem(c):
    return f"opensubtitles.com {c['file_id']}"


def escolha(video, cands, feitas, recusadas, baixadas):
    """Próxima candidata a baixar, ou None se já deu certo, se há uma esperando instalação ou se acabaram."""
    if video in feitas or any(b['video'] == video and (video, b.get('site')) not in recusadas for b in baixadas):
        return None
    usadas = {b.get('site') for b in baixadas if b['video'] == video}
    if len(usadas) >= MAXIMO:
        return None
    return next((c for c in cands if origem(c) not in usadas), None)


def baixar():
    F, cand, B = {f['video'] for f in le(AQUI / 'falta_baixar.json', [])}, le(CAND), le(BAIXADAS, [])
    feitas = {x['p'] for x in linhas(AQUI / 'leg_feitas.jsonl')}
    recusadas = {(x['p'], x['origem']) for x in linhas(AQUI / 'leg_rever.jsonl')}
    fila = [(v, e) for v, cs in cand.items() if v in F and (e := escolha(v, cs, feitas, recusadas, B))]
    print(len(fila), 'a baixar')
    if not fila:
        return
    ps, c = Prazo(), Cliente()
    c.entra()
    for v, e in fila:
        if ps.acabou():
            break
        j = c.pede('POST', '/download', json={'file_id': e['file_id']})
        u = urlparse(j['link'])
        if u.scheme != 'https' or not (u.hostname or '').endswith('.opensubtitles.com'):
            raise Parar('endereço de download inesperado.')
        with requests.get(j['link'], timeout=60, stream=True, headers={'User-Agent': AGENTE}) as r:  # sem a chave nem o login
            r.raise_for_status()
            b = r.raw.read(3_000_001, decode_content=True)
        if len(b) > 3_000_000:
            print('GRANDE DEMAIS', v)
            continue
        p = PASTA_LEG / f"{e['file_id']}.srt"
        grava(p, b)
        B.append({'video': v, 'arquivo': p.as_posix(), 'idioma': e['idioma'], 'site': origem(e)})
        grava(BAIXADAS, B)
        print('BAIXADA', e['idioma'], '|', v[-70:], '| restam hoje', j.get('remaining'), flush=True)
        if j.get('remaining') == 0:
            raise Parar('o limite diário de downloads acabou. Continue amanhã.')


if __name__ == '__main__':
    cmd = {f.__name__: f for f in (buscar, baixar)}
    if len(sys.argv) < 2 or sys.argv[1] not in cmd:
        sys.exit(__doc__)
    try:
        cmd[sys.argv[1]]()
    except Parar as e:
        sys.exit(f'PARADO: {e}')
