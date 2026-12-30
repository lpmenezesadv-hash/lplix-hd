"""Testes do preparar.py, sem internet nem chaves de verdade. Uso: python -B testar_preparar.py"""
import contextlib, io, json, os, subprocess, sys, tempfile
from pathlib import Path

S = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(S))
import preparar as P

n = [0, 0]


def ok(c, nome):
    n[0] += 1
    n[1] += not c
    if not c:
        print('FALHOU', nome)


T = Path(tempfile.mkdtemp(prefix='lplix-teste-'))
P.TMDB, P.OPEN = T / 'tmdb.txt', T / 'opensubtitles.json'
for k in ('API_KEY', 'USUARIO', 'SENHA'):
    os.environ.pop('OPENSUBTITLES_' + k, None)
TOKEN, codigo, pedidos = 'aaa.bbb-1.ccc_2', [200], []
P.consulta = lambda url, c: pedidos.append((url, c)) or codigo[0]
ok(P.tipo_tmdb('0123456789abcdef' * 2) == 'chave curta' and P.tipo_tmdb(TOKEN) == 'token' and P.tipo_tmdb('oi') == 'estranho', 'tipos de credencial')
ok('curta' in P.ve_tmdb('0123456789abcdef' * 2)[1] and not pedidos, 'chave curta explicada sem ir à internet')
ok(P.ve_tmdb(TOKEN)[0] is True and pedidos[-1][1] == {'Authorization': 'Bearer ' + TOKEN} and TOKEN not in pedidos[-1][0], 'token só no cabeçalho')
codigo[0] = 401
ok(P.ve_tmdb(TOKEN)[0] is False, 'token recusado')
codigo[0] = None
ok(P.ve_tmdb(TOKEN)[0] is None, 'sem internet não é erro do token')
codigo[0] = 200
cheio = {'api_key': 'CHAVE', 'usuario': 'u', 'senha': 'SEGREDO'}
ok(P.ve_open({})[0] is False and P.ve_open({'api_key': 'x'})[0] is False and P.ve_open(cheio)[0] is True, 'OpenSubtitles')
ok('SEGREDO' not in str(pedidos), 'a senha não é enviada na conferência')
P.OPEN.write_text('{quebrado', encoding='utf-8')
ok(P.le_open()['api_key'] is None, 'arquivo quebrado não derruba')
P.OPEN.write_text(json.dumps(cheio), encoding='utf-8')
P.TMDB.write_text('\ufeff' + TOKEN + '\n', encoding='utf-8')
b = io.StringIO()
with contextlib.redirect_stdout(b):
    P.conferir()
ok('token aceito' in b.getvalue() and not any(x in b.getvalue() for x in (TOKEN, 'CHAVE', 'SEGREDO')), 'a conferência não mostra chaves')
r = subprocess.run([sys.executable, '-B', str(S / 'preparar.py'), 'chaves'], stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
ok(r.returncode != 0, 'chaves só em terminal de verdade')
print(n[0], 'conferências,', n[1], 'falha(s)')
sys.exit(1 if n[1] else 0)
