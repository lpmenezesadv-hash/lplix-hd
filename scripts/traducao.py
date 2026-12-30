"""Etapa 4B. Traduzir ou adaptar legendas para o português do Brasil.

python -B traducao.py J: marcas                      acha legendas pt-br com marcas de Portugal (candidatas a adaptar)
python -B traducao.py J: estrangeiras                exporta todas as que estão em outro idioma, para traduzir
python -B traducao.py J: exportar "<vídeo>" [...]    -> traducao/<nome>.txt com uma legenda por linha: numero|texto (quebra = " // ")
python -B traducao.py J: aplicar <nome> [--gravar]   junta traducao/<nome>.sai.txt, confere e grava com os mesmos tempos
python -B traducao.py J: ouvir <nome> 12 45 [--lingua en]   transcreve o áudio original nessas legendas, para tirar dúvida
O .sai.txt pode trazer só as linhas que mudam (adaptação) ou todas (tradução: use --todas para exigir).
"""
from comum import *

D = AQUI / 'traducao'
MAPA = D / 'mapa.json'


def marcas():
    from legendas import alvos
    r = []
    for t, v in alvos()[0]:
        s = ativa(DISCO / v['p'])
        if s:
            x = dec(s.read_bytes())
            if not idioma(x)[0].startswith('pt'):
                continue
            m = [a.lower() for a in DE_PORTUGAL.findall(x)]
            n = len(x.split()) or 1
            if len(m) >= 4 or idioma(x)[0] == 'pt-pt':
                r.append((len(m) * 1000 / n, len(m), v['p'], sorted(set(m))[:7]))
    for x in sorted(r, reverse=True):
        print('%.1f por mil | %d | %s | %s' % x)
    print(len(r), 'legendas com marcas de Portugal')


def exportar(vs):
    from sincronia import parse
    M = le(MAPA)
    for p in vs:
        s = ativa(DISCO / p)
        if not s:
            print('sem legenda ao lado:', p)
            continue
        nome = re.sub(r'\W+', '-', norm(Path(p).stem))[:40].strip('-') + '-' + hashlib.md5(p.encode()).hexdigest()[:4]
        c = parse(dec(s.read_bytes()))
        grava(D / f'{nome}.txt', '\n'.join(f"{i}|{x[2].replace(chr(10), ' // ')}" for i, x in enumerate(c)) + '\n')
        M[nome] = {'video': p, 'legenda': rel(s), 'falas': len(c)}
        print(nome, len(c), 'legendas', D / f'{nome}.txt')
    grava(MAPA, M)


def estrangeiras():
    from legendas import alvos
    vs = [v['p'] for _, v in alvos()[0] if (s := ativa(DISCO / v['p'])) and idioma(dec(s.read_bytes()))[0] not in ('pt-br', 'pt-pt', '?')]
    exportar(vs)
    print(len(vs), 'a traduzir')


def tabela(f):
    return {int(l.split('|', 1)[0]): l.split('|', 1)[1].strip() for l in Path(f).read_text(encoding='utf-8-sig').splitlines() if re.match(r'\d+\|', l)}


def aplicar(nome):
    from sincronia import escreve, parse
    m, s = le(MAPA)[nome], None
    s = DISCO / m['legenda']
    c, E, S = parse(dec(s.read_bytes())), tabela(D / f'{nome}.txt'), tabela(D / f'{nome}.sai.txt')
    if len(c) != len(E) or any(x[2].replace('\n', ' // ').strip() != E[i] for i, x in enumerate(c)):
        sys.exit('PARADO: a legenda do HD mudou depois da exportação.')
    if set(S) - set(E) or '--todas' in sys.argv and set(E) - set(S):
        sys.exit(f'PARADO: números que não batem: {sorted(set(S) ^ set(E))[:10]}')
    N = [[a, b, S.get(i, E[i]).replace(' // ', '\n')] for i, (a, b, x) in enumerate(c)]
    for i in S:
        t = N[i][2].replace('\n', ' // ')
        larg = max(len(re.sub('<.*?>', '', x)) for x in N[i][2].split('\n'))
        if not t.strip() or re.search(r', (?:// )?e ', t) or larg > 48 or t.count(' // ') > max(1, E[i].count(' // ')) or DE_PORTUGAL.search(t):
            print('  ver', i, t)
    muda = sum(S[i] != E[i] for i in S)
    print(nome, '|', len(c), 'legendas |', muda, 'mudam | idioma do resultado:', idioma('\n'.join(x[2] for x in N))[0])
    if '--gravar' in sys.argv:
        if any(not x[2].strip() for x in N):
            sys.exit('PARADO: há legenda vazia.')
        destino = (DISCO / m['video']).with_suffix('.srt')
        escreve(destino, N)
        print('GRAVADA em', destino)


def ouvir(nome, nums):
    import numpy as np
    from sincronia import parse
    m = le(MAPA)[nome]
    c = parse(dec((DISCO / m['legenda']).read_bytes()))
    w = modelo_de_voz('small')
    lg = opcao('lingua')
    for k in nums:
        b = subprocess.run(['ffmpeg', '-v', 'quiet', '-ss', str(max(0, c[k][0] - 6)), '-t', '16', '-i', str(DISCO / m['video']), '-map', '0:a:0', '-ac', '1', '-ar', '16000',
                            '-f', 's16le', '-'], capture_output=True).stdout
        g, i = w.transcribe(np.frombuffer(b, np.int16).astype(np.float32) / 32768, language=lg, condition_on_previous_text=False)
        print(k, '|', c[k][2].replace('\n', ' // '), '|>', i.language, ' '.join(x.text.strip() for x in g), flush=True)


if __name__ == '__main__':
    a = [x for x in sys.argv[2:] if not x.startswith('--')]
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'marcas':
        marcas()
    elif c == 'estrangeiras':
        estrangeiras()
    elif c == 'exportar' and a:
        exportar(a)
    elif c == 'aplicar' and a:
        aplicar(a[0])
    elif c == 'ouvir' and len(a) > 1:
        ouvir(a[0], [int(x) for x in a[1:] if x.isdigit()])
    else:
        sys.exit(__doc__)
