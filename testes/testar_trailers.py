"""Testes dos trailers, sem HD, chave nem internet (precisa do ffmpeg). Uso: python -B testar_trailers.py"""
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
import subprocess
co = types.ModuleType('coletor'); sys.modules['coletor'] = co
co.API, co.tm = '', None
VID = [{'site': 'YouTube', 'type': 'Teaser', 'key': 'en1', 'iso_639_1': 'en'}, {'site': 'Vimeo', 'type': 'Trailer', 'key': 'v', 'iso_639_1': 'en'}, {'site': 'YouTube', 'type': 'Trailer', 'key': 'pt1', 'iso_639_1': 'pt'}]
co.pega = lambda s, url, **k: types.SimpleNamespace(json=lambda: {'results': [] if '/tv/' in url else VID})
import trailers as R
from comum import AQUI, TITULOS, grava, le

n = [0, 0]


def ok(c, nome):
    n[0] += 1
    n[1] += not c
    if not c:
        print('FALHOU', nome)


b = {'original': 'x', 'ano': 2001, 'situacao': 'ok'}
grava(AQUI / 'plano.json', [{**b, 'titulo': 'F', 'tipo_tmdb': 'movie', 'tmdb': 1, 'chave': 'movie-1', 'videos': [{'p': 'f.mkv'}]},
                            {**b, 'titulo': 'G', 'tipo_tmdb': 'movie', 'tmdb': 2, 'chave': 'movie-2', 'videos': [{'p': 'g.mkv'}]},
                            {**b, 'titulo': 'S', 'tipo_tmdb': 'tv', 'tmdb': 5, 'chave': 'tv-5', 'videos': [{'p': 's.mkv', 'temporada': 2, 'episodio': 1}]}])
R.links()
c = (AQUI / 'trailers_links.csv').read_text(encoding='utf-8-sig').splitlines()
ok(len(c) == 5 and c[1].endswith('v=pt1') and c[2].endswith('v=en1'), 'português primeiro e só YouTube')


def video(nome, seg=20):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'testsrc=s=320x180:r=5:d={seg}', '-f', 'lavfi', '-i', f'sine=d={seg}', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-shortest', str(R.MEUS / nome)], check=True)


video('movie-1.mp4'); video('movie-2.pt.mp4'); video('tv-5-t02.mp4'); video('movie-99.mp4'); (R.MEUS / 'movie-1.srt').write_text('1\n00:00:01,000 --> 00:00:02,000\nOlá\n', encoding='cp1252')
R.registrar()
j = le(TITULOS / 'movie-1' / 'trailer.json')
ok(j['legenda'] == 'trailer.srt' and j['altura'] == 180 and 'Olá' in (TITULOS / 'movie-1' / 'trailer.srt').read_text(encoding='utf-8-sig'), 'com legenda')
ok(le(TITULOS / 'movie-2' / 'trailer.json')['idioma'].startswith('dublado'), 'dublado')
ok((TITULOS / 'tv-5' / 'trailer-t02.mp4').exists() and not (TITULOS / 'movie-99').exists(), 'temporada e nome desconhecido')
ok([k for k, v in R.alvos()] == ['tv-5-t02'], 'só falta legendar o que está no idioma original')
(TITULOS / 'movie-2' / 'trailer.mp4').unlink(); (R.MEUS / 'movie-2.pt.mp4').unlink(); video('movie-2.mp4', 5); R.registrar()
ok(not (TITULOS / 'movie-2' / 'trailer.mp4').exists(), 'curto demais é recusado')
grava(R.FALAS / 'tv-5-t02.json', {'falas': [{'n': 1, 'de': 1, 'ate': 2, 'fala': 'Hi'}]}); grava(R.TRAD / 'tv-5-t02.json', {'falas': {'1': 'Oi'}}); R.montar()
ok('Oi' in (TITULOS / 'tv-5' / 'trailer-t02.srt').read_text(encoding='utf-8-sig'), 'legenda montada')
print(n[0], 'conferências,', n[1], 'falha(s)')
sys.exit(1 if n[1] else 0)
