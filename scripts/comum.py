"""Base comum da skill lplix-hd. Todo script recebe o alvo primeiro: python -B script.py J: ...

O estado de cada HD fica em C:/Users/<usuário>/lplix-hds/<nome>-<série>/ (a série do volume, não a letra,
identifica o HD, então trocar de letra não perde nada). Todos os caminhos guardados são relativos à raiz do HD.
"""
import ctypes, hashlib, json, msvcrt, os, re, subprocess, sys, time, unicodedata
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
VIDEO = {'.avi', '.mkv', '.mp4', '.rmvb', '.divx', '.mpg', '.mpeg', '.m4v', '.wmv', '.mov', '.ts', '.m2ts', '.flv', '.ogm', '.webm', '.rm', '.iso'}
LEGENDA = {'.srt', '.ass', '.ssa', '.sub', '.idx', '.vtt', '.smi'}
PERIGO = {'.exe', '.scr', '.bat', '.cmd', '.vbs', '.js', '.lnk', '.msi', '.com', '.pif'}
PROPAGANDA = re.compile(r'bludv\.|comandotorrents\.com\.mp4$|\bsample\b|torrentdosfilmes\.\w+$|^rarbg', re.I)
SISTEMA = {'$recycle.bin', 'recycler', 'system volume information', 'lplix', 'found.000'}
CATEGORIAS = ('Filmes', 'Séries', 'DESENHOS')
GENEROS = ['Aventura', 'Ação', 'Biográfico', 'Comédia', 'Documentário', 'Drama', 'Fantasia', 'Faroeste', 'Ficção Científica', 'Guerra',
           'Infantil e Família', 'Policial', 'Romance', 'Samurai e Artes Marciais', 'Suspense', 'Terror', 'Épico e Histórico']


def _volume(letra):
    nome, serie = ctypes.create_unicode_buffer(261), ctypes.c_uint32()
    if not ctypes.windll.kernel32.GetVolumeInformationW(letra + ':\\', nome, 261, ctypes.byref(serie), None, None, None, 0):
        sys.exit(f'O disco {letra}: não está ligado.')
    return nome.value or 'HD', f'{serie.value:08X}'


def _alvo():
    if len(sys.argv) < 2 or not re.match(r'^[A-Za-z]:', sys.argv[1]):
        sys.exit('Diga o HD primeiro, por exemplo: python -B inventario.py J:')
    a = sys.argv.pop(1)
    if a[0].upper() == os.environ.get('SystemDrive', 'C:')[0].upper():
        sys.exit('Este é o disco do Windows. A skill só trabalha em HDs de vídeos.')
    return a[0].upper(), a[2:].strip('\\/').replace('\\', '/')


LETRA, PASTA = _alvo()
DISCO = Path(LETRA + ':/')
NOME, SERIE = _volume(LETRA)
AQUI = Path(os.environ.get('LPLIX_ESTADO') or Path.home() / 'lplix-hds') / f"{re.sub(r'[^A-Za-z0-9]+', '-', NOME).strip('-') or 'HD'}-{SERIE}"
AQUI.mkdir(parents=True, exist_ok=True)
TITULOS = AQUI / 'titulos'  # ficha, capa e trailer de cada título antes de irem ao HD


def le(p, padrao=None):
    p = Path(p)
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else ({} if padrao is None else padrao)


def linhas(p):
    """Lê um .jsonl; linha cortada por queda de energia é ignorada."""
    out = []
    if Path(p).exists():
        for l in Path(p).read_text(encoding='utf-8').splitlines():
            try:
                out.append(json.loads(l))
            except ValueError:
                pass
    return out


def anota(p, d):
    with open(p, 'a', encoding='utf-8') as f:
        f.write(json.dumps(d, ensure_ascii=False) + '\n')


def grava(destino, dados):
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    if not isinstance(dados, (bytes, str)):
        dados = json.dumps(dados, ensure_ascii=False, indent=1)
    t = destino.with_name(destino.name + '.parcial')
    t.write_bytes(dados if isinstance(dados, bytes) else dados.encode('utf-8'))
    os.replace(t, destino)


CONFIG = AQUI / 'config.json'
CFG = {'base': None, 'pastas': [], 'pular': [], 'sem_legenda': ['cinema em casa'], **le(CONFIG)}


def acha_base():
    """Pasta com Filmes, Séries ou DESENHOS, até 1 nível abaixo da raiz (o app procura até 2)."""
    for d in [DISCO] + sorted(x for x in DISCO.iterdir() if x.is_dir() and x.name.lower() not in SISTEMA):
        try:
            if any((d / c).is_dir() for c in CATEGORIAS) and any(d.glob('*/*/*/LPLIX/ficha.json')):
                return d
        except OSError:
            pass
    return DISCO / 'Diversos'


BASE = DISCO / CFG['base'] if CFG['base'] else acha_base()
rel = lambda p: Path(p).relative_to(DISCO).as_posix()


def vivo():
    """HD desligado no meio do trabalho: parar já, sem registrar como defeito do vídeo o que foi falha do disco."""
    try:
        os.listdir(DISCO)
        if _volume(LETRA)[1] == SERIE:
            return
    except OSError:
        pass
    print(f'PARADO: o HD {NOME} ({LETRA}:) foi desligado ou parou de responder. Ligue e rode de novo: continua de onde parou.', flush=True)
    os._exit(3)


def trava():
    """Uma leitura pesada por vez em cada HD. A trava some sozinha se o programa cair."""
    f = open(AQUI / 'em_uso.trava', 'a+')
    f.seek(0)
    try:
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        sys.exit('PARADO: outra etapa já está usando este HD. Espere terminar.')
    return f


def opcao(nome, padrao=None):
    """--nome valor, ou True quando vem sem valor."""
    if '--' + nome not in sys.argv:
        return padrao
    i = sys.argv.index('--' + nome)
    v = sys.argv[i + 1] if i + 1 < len(sys.argv) and not sys.argv[i + 1].startswith('--') else True
    return v


class Prazo:
    def __init__(self):
        self.fim = time.time() + 60 * float(opcao('min', 100000))

    def acabou(self):
        return time.time() > self.fim


def percorre():
    """(pasta, arquivos) do que está no alcance, sem lixeira, LPLIX e pastas puladas."""
    pular = [p.lower().strip('/') for p in CFG['pular']]
    for raiz in [DISCO / p for p in ([PASTA] if PASTA else CFG['pastas'] or [''])]:
        if not raiz.is_dir():
            sys.exit(f'Pasta não encontrada: {raiz}')
        for r, ds, fs in os.walk(raiz):
            if BASE != DISCO and BASE in Path(r).parents:  # o que já foi separado em títulos organizados não volta ao catálogo
                ds[:] = [d for d in ds if d.lower() not in ('extras', 'legendas anteriores')]
            ds[:] = sorted(d for d in ds if d.lower() not in SISTEMA and (rel(Path(r, d)).lower() not in pular))
            yield Path(r), fs


def norm(s):
    s = unicodedata.normalize('NFKD', (s or '').lower().replace('&', ' e '))
    return re.sub(r'[^a-z0-9]+', ' ', ''.join(c for c in s if not unicodedata.combining(c))).strip()


def natural(p):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r'(\d+)', str(p))]


def limpo(s):
    s = re.sub(r'\s*:\s*', ' - ', s).replace('/', '-')
    return re.sub(r'\s+', ' ', re.sub(r'[<>"|?*\\]', '', s)).strip(' .')


def dec(b):
    if b[:2] in (b'\xff\xfe', b'\xfe\xff'):
        return b.decode('utf-16', 'replace')
    try:
        return b.decode('utf-8-sig')
    except UnicodeDecodeError:
        return b.decode('cp1252', 'replace')


PALAVRAS = {'pt': 'não que você uma está isso ele ela para com muito são foi também então eu mas meu minha aqui',
            'es': 'no que una está eso él ella para con muy son fue también entonces yo pero mi aquí usted qué el los las',
            'en': 'the you and that is what this have not with for are was your',
            'it': 'non che una sono questo per con molto è anche allora ma mio qui cosa il gli della',
            'de': 'ich nicht sie das ist und der die wir ein eine mit was war aber auch haben wenn für auf',
            'fr': "ne pas que une est je vous pour avec c'est les des mais dans le la et"}
PALAVRAS = {k: v.split() for k, v in PALAVRAS.items()}
DE_PORTUGAL = re.compile(r"\b(?:factos?|connosco|contactos?|contactar|telemóvel|autocarro|comboio|casa de banho|raparigas?|miúd[oa]s?|acção|direcção|"
                         r"óptim[oa]|génio|prémio|gajos?|equipa|director|dezasseis|dezassete|dezanove|chávena|bebé|económic[oa]|projecto|exactamente|"
                         r"objectivo|(?:est(?:ou|ás|á|ão|amos|ava|avam)) a \w+[aei]r)\b", re.I)


def idioma(t):
    """Idioma pelo TEXTO da legenda (o nome do arquivo e a página do site erram). Devolve (idioma, palavras)."""
    from collections import Counter
    w = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", re.sub(r'<[^>]*>|\{[^}]*\}', ' ', t).lower())
    if len(w) < 80:
        return '?', len(w)
    c = Counter(w)
    s = {l: sum(c[x] for x in L) / len(w) for l, L in PALAVRAS.items()}
    if c['não'] + c['você'] + c['nao'] + c['voce'] + c['uma'] > len(w) * .012:
        s['pt'] += .2
    l = max(s, key=s.get)
    if s[l] < .08:
        return '?', len(w)
    if l == 'pt':
        forte = len(DE_PORTUGAL.findall(t)) * 1000 / len(w)
        br, po = c['você'] + c['vocês'] + c['voce'], c['tu'] + c['estás'] + c['ti'] + c['és'] + c['tens'] + c['consigo'] + c['connosco']
        l = 'pt-pt' if forte >= 2.5 or po > br and forte >= .8 else 'pt-br'
    return l, len(w)


def disco_de_filme(p):
    """A ISO é de DVD ou de Blu-ray? Procura os nomes das pastas do disco no começo do arquivo (os nomes podem estar em 16 bits)."""
    with open(p, 'rb') as f:
        b = f.read(8 << 20)
    for n, tipo in (('VIDEO_TS', 'dvd'), ('BDMV', 'bluray')):
        if n.encode() in b or n.encode('utf-16-be') in b:
            return tipo
    return None


def _ffprobe(entrada, *antes):
    try:
        r = subprocess.run(['ffprobe', '-v', 'error', '-of', 'json', *antes, '-show_entries',
                            'format=duration:stream=codec_type,codec_name,width,height,r_frame_rate:stream_tags=language,title',
                            entrada], capture_output=True, timeout=90)
        return json.loads(r.stdout or b'{}')
    except (subprocess.TimeoutExpired, ValueError):
        return {}


def _disco(p):
    """Dados do filme principal: no DVD, o título mais longo; no Blu-ray, a lista que o ffmpeg escolhe."""
    if disco_de_filme(p) == 'bluray':
        return _ffprobe('bluray:' + str(p))
    dura, melhor, falhas = lambda j: float(j.get('format', {}).get('duration') or 0), {}, 0
    for n in range(1, 41):
        j = _ffprobe(str(p), '-f', 'dvdvideo', '-title', str(n))
        falhas = 0 if dura(j) else falhas + 1
        if falhas == 2:
            break
        if dura(j) > dura(melhor):
            melhor = j
    return melhor


def sonda(p):
    p = Path(p)
    j = _disco(p) if p.suffix.lower() == '.iso' else _ffprobe(str(p))
    st = j.get('streams', [])
    v = next((s for s in st if s.get('codec_type') == 'video'), {})
    marca = lambda s, k: s.get('tags', {}).get(k)
    fps = (v.get('r_frame_rate') or '0/1').split('/')
    return {'segundos': round(float(j.get('format', {}).get('duration') or 0)), 'video': v.get('codec_name'), 'largura': v.get('width'), 'altura': v.get('height'),
            'fps': round(int(fps[0]) / (int(fps[1]) or 1), 3),
            'audios': [marca(s, 'language') for s in st if s.get('codec_type') == 'audio'],
            'internas': [[marca(s, 'language'), marca(s, 'title'), s.get('codec_name')] for s in st if s.get('codec_type') == 'subtitle']}


def modelo_de_voz(nome):
    """Whisper na placa NVIDIA, se houver; senão no processador, bem mais devagar."""
    try:
        import torch
        os.add_dll_directory(str(Path(torch.__file__).parent / 'lib'))
        placa = torch.cuda.is_available()
    except (ImportError, OSError):
        placa = False
    from faster_whisper import WhisperModel
    return WhisperModel(nome, device='cuda' if placa else 'cpu', compute_type='int8_float16' if placa else 'int8')


def plano():
    return le(AQUI / 'plano.json', [])


def do_plano(prontos=True):
    """Títulos identificados com segurança (ou confirmados na revisão)."""
    return [t for t in plano() if not prontos or t['situacao'] == 'ok']


def ativa(v):
    """Legenda ativa: mesmo nome do vídeo. Aceita também nome.pt-br.srt, que o VLC acha."""
    v = Path(v)
    exata = v.with_suffix('.srt')
    if exata.exists():
        return exata
    c = [x for x in v.parent.iterdir() if x.suffix.lower() == '.srt' and x.name.lower().startswith(v.stem.lower() + '.')] if v.parent.is_dir() else []
    c.sort(key=lambda x: (not re.search(r'\.(pt.?br|pob|por|pt)\.', x.name.lower()), len(x.name)))
    return c[0] if c else None


def chave_audio(v):
    v = Path(v)
    return hashlib.md5(f'{v.name}|{v.stat().st_size}'.encode()).hexdigest()
