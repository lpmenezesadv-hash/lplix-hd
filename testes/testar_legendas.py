"""Testes da busca de legendas, sem HD, conta nem internet. Uso: python -B testar_legendas.py"""
import json, os, sys, tempfile, types
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
T = Path(tempfile.mkdtemp(prefix='lplix-teste-'))
os.environ.update(LPLIX_ESTADO=str(T), OPENSUBTITLES_API_KEY='teste', OPENSUBTITLES_USUARIO='u', OPENSUBTITLES_SENHA='s')
sys.path.insert(0, str(SCRIPTS))
# comum.py exige um HD ligado: aqui entra uma versão com pastas de teste no lugar dele
s = (SCRIPTS / 'comum.py').read_text(encoding='utf-8')
a, b = s.index('LETRA, PASTA = _alvo()'), s.index("AQUI.mkdir(")
s = s[:a] + f"LETRA, PASTA, DISCO, NOME, SERIE, AQUI = 'X', '', Path({str(T / 'hd')!r}), 'T', '0', Path({str(T / 'estado')!r})\nDISCO.mkdir()\n" + s[b:]
s = s.replace('def vivo():', 'def _vivo_real():', 1) + '\n\ndef vivo():\n    pass\n'
m = types.ModuleType('comum'); m.__file__ = str(SCRIPTS / 'comum.py'); sys.modules['comum'] = m
sys.argv = ['teste']
exec(compile(s, 'comum.py', 'exec'), m.__dict__)
import legendas_api as L
from comum import AQUI, DISCO, anota, grava, idioma, le

L.time.sleep = lambda s: None
n = [0, 0]


def ok(c, nome):
    n[0] += 1
    n[1] += not c
    if not c:
        print('FALHOU', nome)


def leg(fid, lg='pt-BR', nota=0, votos=0, rel='', **k):
    return {'attributes': {'language': lg, 'ratings': nota, 'votes': votos, 'release': rel, 'download_count': 1, 'files': [{'file_id': fid, 'cd_number': 1}], **k}}


ids = lambda r, **f: [c['file_id'] for c in L.candidatas(r, {'video': 'Filme.2001.1080p.BluRay.mkv', 'fps': 23.976, 'nivel': 0, **f})]
ok(ids([leg(1, nota=10, votos=1), leg(2, nota=9, votos=100)]) == [2, 1], 'um voto 10 não vence cem votos 9')
ok(ids([leg(1, nota=9, votos=50, rel='x DVDRip'), leg(2, rel='x 1080p BluRay')]) == [2, 1], 'em português, a mesma versão vale mais que a nota')
ok(ids([leg(1, 'en', 9, 50, 'x DVDRip'), leg(2, 'fr', 3, 50, 'x 1080p BluRay')], nivel=2) == [1, 2], 'em outro idioma, vale a avaliação')
ok(ids([leg(1), leg(2, moviehash_match=True)]) == [2, 1], 'arquivo idêntico vem primeiro')
ok(ids([leg(1, machine_translated=True), leg(2, ai_translated=True), leg(3, foreign_parts_only=True)]) == [], 'tradução automática e parcial ficam de fora')
dois = leg(1); dois['attributes']['files'] = [{'file_id': 12, 'cd_number': 2}, {'file_id': 11, 'cd_number': 1}]
ok(ids([dois]) == [] and ids([dois], partes=2, parte=2) == [12], 'número de discos')

p = DISCO / 'a.bin'; p.write_bytes(bytes(200000))
ok(L.hash_do_filme(p) == f'{200000:016x}', 'impressão digital')

de = 'Ich weiß nicht, was das ist, aber wir haben die Zeit und du bist nicht allein mit der Frau. ' * 12
ok(idioma(de)[0] == 'de', 'reconhece alemão')
for lg, t in (('en', 'I do not know what this is but you have the time and we are not alone with that. '), ('pt-br', 'Eu não sei o que você quer mas ela está aqui com uma amiga e não vai embora. '), ('es', 'No sé qué es lo que usted quiere pero ella está aquí con una amiga y los niños. ')):
    ok(idioma(t * 12)[0] == lg, 'reconhece ' + lg)

# busca e baixa contra um servidor falso
pedidos = []


class Resposta:
    def __init__(self, j, code=200):
        self.j, self.status_code, self.headers = j, code, {}
    def json(self): return self.j
    def raise_for_status(self): pass
    def __enter__(self): return self
    def __exit__(self, *a): pass
    @property
    def raw(self): return types.SimpleNamespace(read=lambda *a, **k: b'1\r\n00:00:01,000 --> 00:00:02,000\r\nOi\r\n')


def pede(self, metodo, url, **k):
    pedidos.append((metodo, url, k))
    if url.endswith('/login'):
        return Resposta({'token': 'tk', 'base_url': 'vip-api.opensubtitles.com'})
    if url.endswith('/download'):
        return Resposta({'link': LINK, 'remaining': 5})
    q = k['params']
    if q.get('tmdb_id') == 1 and q['languages'] == 'pt-br':
        return Resposta({'data': [leg(100, votos=9, nota=9), leg(101)]})
    if q.get('parent_tmdb_id') == 2 and q['languages'] == 'de,en,es,fr,it':
        return Resposta({'data': [leg(200, 'es', 6, 90), leg(201, 'en', 9, 90)]})
    return Resposta({'data': []})


LINK = 'https://www.opensubtitles.com/download/x'
L.requests.Session.request = pede
diretos = []
L.requests.get = lambda u, **k: diretos.append(k) or Resposta({})
base = {'original': '', 'ano': 2001, 'fps': None, 'partes': 1, 'parte': 1}
grava(AQUI / 'falta_baixar.json', [{**base, 'video': 'f.mkv', 'titulo': 'F', 'tmdb': 1, 'tipo_tmdb': 'movie', 'tem': 'sem legenda'},
                                   {**base, 'video': 's.mkv', 'titulo': 'S', 'tmdb': 2, 'tipo_tmdb': 'tv', 'temporada': 1, 'episodio': 3, 'tem': 'sem legenda'},
                                   {**base, 'video': 'i.mkv', 'titulo': 'I', 'tmdb': 3, 'tipo_tmdb': 'movie', 'tem': 'en ao lado'}])
L.buscar()
c = le(L.CAND)
ok([x['file_id'] for x in c['f.mkv']] == [100, 101], 'pt-br achada para nisso')
ok([x['file_id'] for x in c['s.mkv']] == [201, 200], 'sem português, a mais bem avaliada')
ok(sum(q[2]['params'].get('tmdb_id') == 1 for q in pedidos) == 1 and sum(q[2]['params'].get('tmdb_id') == 3 for q in pedidos) == 2, 'não procura além do preciso')
ok(all(list(q[2]['params']) == sorted(q[2]['params']) for q in pedidos), 'parâmetros em ordem')
L.baixar()
B = le(L.BAIXADAS, [])
ok([(b['video'], b['idioma']) for b in B] == [('f.mkv', 'pt-br'), ('s.mkv', 'en')], 'baixa a primeira de cada')
ok(all('Api-Key' not in k.get('headers', {}) and 'Authorization' not in k.get('headers', {}) for k in diretos), 'credencial não vai no link do arquivo')
ok([q[1] for q in pedidos if q[1].endswith('/download')][0].startswith('https://vip-api.'), 'usa o servidor dado no login')
L.baixar(); ok(len(le(L.BAIXADAS, [])) == 2, 'espera a instalação antes de baixar outra')
anota(AQUI / 'leg_rever.jsonl', {'p': 'f.mkv', 'origem': B[0]['site']}); anota(AQUI / 'leg_feitas.jsonl', {'p': 's.mkv'})
L.baixar(); B = le(L.BAIXADAS, [])
ok(len(B) == 3 and B[2]['site'].endswith(' 101'), 'recusada: pega a próxima')
LINK = 'https://exemplo.com/x'; grava(L.BAIXADAS, []); (AQUI / 'leg_rever.jsonl').unlink()
try:
    L.baixar(); ok(False, 'endereço estranho aceito')
except L.Parar:
    ok(True, '')
print(n[0], 'conferências,', n[1], 'falha(s)')
sys.exit(1 if n[1] else 0)
