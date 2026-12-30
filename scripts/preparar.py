"""Etapa 0. Confere se o computador está pronto e grava as chaves. Não precisa de HD ligado.

python -B preparar.py            diz o que já está certo, o que falta e como resolver (não muda nada)
python -B preparar.py chaves     a própria pessoa digita as chaves aqui, no terminal dela; nada aparece na tela
As chaves ficam só neste computador: %USERPROFILE%\\tmdb.txt e %USERPROFILE%\\opensubtitles.json.
"""
import getpass, importlib.util, json, os, re, shutil, sys, urllib.error, urllib.request
from pathlib import Path

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
TMDB, OPEN = Path.home() / 'tmdb.txt', Path.home() / 'opensubtitles.json'
AGENTE = 'LPLIX v1.1'
PACOTES = {'requests': 'requests', 'numpy': 'numpy', 'PIL': 'Pillow', 'faster_whisper': 'faster-whisper'}


def consulta(url, cabecalhos):
    """Código da resposta, ou None sem internet."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENTE, 'Accept': 'application/json', **cabecalhos}), timeout=20) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except OSError:
        return None


def tipo_tmdb(t):
    """O TMDB mostra duas credenciais parecidas; a skill usa a longa."""
    if not t:
        return 'vazio'
    if re.fullmatch(r'[0-9a-f]{32}', t):
        return 'chave curta'
    return 'token' if t.isascii() and re.fullmatch(r'[\w-]+\.[\w-]+\.[\w-]+', t) else 'estranho'


def ve_tmdb(t):
    k = tipo_tmdb(t)
    if k == 'vazio':
        return False, 'falta o token do TMDB'
    if k == 'chave curta':
        return False, 'esta é a "Chave da API", a curta. A skill usa o "Token de Leitura da API" (API Read Access Token), o texto bem mais longo da mesma página'
    if k == 'estranho':
        return False, 'isto não parece o token de leitura do TMDB; copie de novo, inteiro'
    c = consulta('https://api.themoviedb.org/3/authentication', {'Authorization': 'Bearer ' + t})
    return {200: (True, 'token aceito pelo TMDB'), 401: (False, 'o TMDB recusou o token; copie de novo')}.get(c, (None, 'não consegui conferir com o TMDB agora' + (f' (erro {c})' if c else ', sem internet')))


def ve_open(d):
    if not d.get('api_key'):
        return False, 'falta a chave do OpenSubtitles.com'
    if not str(d['api_key']).isascii():
        return False, 'a chave do OpenSubtitles.com tem caracteres estranhos; copie de novo'
    if not (d.get('usuario') and d.get('senha')):
        return False, 'falta o usuário ou a senha do OpenSubtitles.com'
    c = consulta('https://api.opensubtitles.com/api/v1/subtitles?tmdb_id=550', {'Api-Key': d['api_key']})
    if c == 200:
        return True, 'chave aceita na busca do OpenSubtitles.com (usuário e senha só são testados no primeiro download)'
    if c in (401, 403):
        return False, f'o OpenSubtitles.com recusou a chave (erro {c})'
    return None, 'não consegui conferir com o OpenSubtitles.com agora' + (f' (erro {c})' if c else ', sem internet')


def le_tmdb():
    return TMDB.read_text(encoding='utf-8-sig').strip() if TMDB.exists() else ''


def le_open():
    try:
        d = json.loads(OPEN.read_text(encoding='utf-8-sig')) if OPEN.exists() else {}
    except ValueError:
        d = {}
    v = os.environ
    return {b: v.get('OPENSUBTITLES_' + a) or d.get(b) for a, b in (('API_KEY', 'api_key'), ('USUARIO', 'usuario'), ('SENHA', 'senha'))}


def conferir():
    faltam = 0

    def diz(ok, nome, detalhe, conserto='', opcional=False):
        nonlocal faltam
        faltam += ok is False and not opcional
        print(('[ok]     ' if ok else '[?]      ' if ok is None else '[opção]  ' if opcional else '[FALTA]  ') + nome + ': ' + detalhe)
        if ok is False and conserto:
            print('         ' + conserto)

    diz(os.name == 'nt', 'Windows', 'sim' if os.name == 'nt' else 'a skill só funciona no Windows')
    diz(sys.version_info >= (3, 12), 'Python', sys.version.split()[0], 'instale o Python 3.12 ou mais novo: https://www.python.org/downloads/')
    for modulo, nome in PACOTES.items():
        tem = importlib.util.find_spec(modulo) is not None
        diz(tem, nome, 'instalado' if tem else 'não instalado', 'rode na pasta da skill: python -m pip install -r requirements.txt')
    for x in ('ffmpeg', 'ffprobe'):
        diz(bool(shutil.which(x)), x, 'encontrado' if shutil.which(x) else 'não encontrado', 'rode: winget install Gyan.FFmpeg e depois abra um terminal novo')
    ok, d = ve_tmdb(le_tmdb())
    diz(ok, 'TMDB', d, 'passo a passo em references/primeiros-passos.md')
    ok, d = ve_open(le_open())
    diz(ok, 'OpenSubtitles.com', d, 'só é preciso para baixar legendas; passo a passo em references/primeiros-passos.md', opcional=True)
    placa = bool(shutil.which('nvidia-smi'))
    diz(placa and importlib.util.find_spec('torch') is not None, 'Placa NVIDIA', 'achada' if placa else 'não achada; a transcrição usa o processador e demora mais',
        'para usar a placa, instale o torch com CUDA: https://pytorch.org/get-started/locally/' if placa else '', opcional=True)
    livre = shutil.disk_usage(Path.home()).free / 1e9
    diz(livre > 15, 'Espaço no disco do Windows', f'{livre:.0f} GB livres', 'deixe uns 15 GB livres para os modelos de voz e o material de trabalho')
    print('\n' + (f'Ainda falta resolver: {faltam}.' if faltam else 'Nada obrigatório faltando. Ligue o HD e peça ao Claude: "organiza o HD J: para o LPLIX".'))
    return faltam


def grava(p, texto):
    t = p.with_name(p.name + '.parcial')
    t.write_text(texto, encoding='utf-8')
    os.replace(t, p)


def terminal():
    """Há uma pessoa digitando? No Windows, isatty() também aceita a entrada vazia (NUL) e o programa ficaria preso."""
    try:
        if os.name != 'nt':
            return sys.stdin.isatty()
        import ctypes, msvcrt
        k = ctypes.WinDLL('kernel32')
        return bool(k.GetConsoleMode(ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdin.fileno())), ctypes.byref(ctypes.c_uint32())))
    except (AttributeError, OSError, ValueError):
        return False


def chaves():
    if not terminal():
        sys.exit('Rode este comando você mesmo, em um terminal seu. As chaves não devem passar pela conversa com o Claude.')
    print('Cole cada chave e aperte Enter. Nada aparece na tela. Enter vazio mantém o que já existe.\n')
    t = getpass.getpass('Token de Leitura do TMDB: ').strip()
    if t:
        ok, d = ve_tmdb(t)
        print('  ' + d)
        if ok is not False:
            grava(TMDB, t)
            print('  gravado')
    k = getpass.getpass('Chave do OpenSubtitles.com (opcional): ').strip()
    if k:
        n = {'api_key': k, 'usuario': input('Usuário do OpenSubtitles.com: ').strip(), 'senha': getpass.getpass('Senha do OpenSubtitles.com: ')}
        ok, d = ve_open(n)
        print('  ' + d)
        if ok is not False:
            grava(OPEN, json.dumps(n, ensure_ascii=False))
            print('  gravado')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'chaves':
        chaves()
    elif len(sys.argv) > 1:
        sys.exit(__doc__)
    else:
        sys.exit(1 if conferir() else 0)
