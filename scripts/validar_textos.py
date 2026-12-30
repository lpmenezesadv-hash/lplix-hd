"""Confere textos contra o CONTRATO.md. Uso: python validar_textos.py <pasta TEXTOS> [chave ...]"""
import json, re, sys
from pathlib import Path

FONTES = {'condensada', 'serifada', 'cartaz', 'manuscrita', 'futurista', 'gotica', 'maquina', 'moderna'}


def luz(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def contraste(a, b):
    a, b = sorted((luz(a), luz(b)), reverse=True)
    return (a + .05) / (b + .05)


def erros(f):
    try:
        j = json.loads(f.read_text(encoding='utf-8'))
    except Exception as e:
        return [f'JSON inválido: {e}']
    r = []
    ok = lambda c, m: None if c else r.append(m)
    try:
        ok(j['chave'] == f.stem, 'chave diferente do nome do arquivo')
        ok(0 < len(j['gancho']) <= 110, 'gancho acima de 110 caracteres')
        n = len(' '.join(j['historia']).split())
        ok(1 <= len(j['historia']) <= 4 and 60 <= n <= 280, f'historia com {n} palavras')
        ok(j['final'] is None or 1 <= len(j['final']) <= 2, 'final')
        ok(0 <= len(j['bastidores']) <= 6 and all(len(x) <= 230 for x in j['bastidores']), 'bastidores')
        ok(0 <= len(j['repare']) <= 4, 'repare')
        ok(j['recepcao'] is None or len(j['recepcao']) <= 310, 'recepcao longa')
        e = j['exclusiva']
        ok(e is None or len(e['titulo']) <= 22 and 3 <= len(e['itens']) <= 6 and all(len(a) <= 26 and len(b) <= 125 for a, b in e['itens']), 'exclusiva')
        ok(2 <= len(j['temas']) <= 6 and all(t == t.lower() for t in j['temas']), 'temas')
        ok(1 <= len(j['clima']) <= 3 and 'lugar' in j and 'epoca' in j and j['fontes'], 'clima, lugar, epoca ou fontes')
        v = j['visual']
        ok(v['fonte'] in FONTES, 'fonte fora da lista')
        cs = [v[k] for k in ('fundo', 'destaque', 'texto_destaque', 'painel')]
        if all(re.fullmatch('#[0-9a-fA-F]{6}', c) for c in cs):
            ok(luz(v['fundo']) < .08 and luz(v['painel']) < .1, 'fundo ou painel claro demais')
            ok(contraste(v['destaque'], v['fundo']) >= 4.5, 'destaque pouco legível sobre o fundo')
            ok(contraste(v['texto_destaque'], v['destaque']) >= 4.5, 'texto_destaque pouco legível')
        else:
            r.append('cor inválida')
    except (KeyError, TypeError, ValueError) as e:
        r.append(f'campo ausente ou com tipo errado: {e!r}')
    t = json.dumps({k: x for k, x in j.items() if k != 'fontes'}, ensure_ascii=False)
    r += [f'vírgula antes de "e": …{m}…' for m in re.findall(r'.{15}, e .{12}', t)]
    r += ['travessão no texto'] if '—' in t else []
    return r


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    D = Path(sys.argv[1])
    fs = [D / f'{c}.json' for c in sys.argv[2:]] or sorted(D.glob('*.json'))
    ruins = 0
    for f in fs:
        e = erros(f) if f.exists() else ['não existe']
        if e:
            ruins += 1
            print(f.stem, '|', '; '.join(e))
    print(len(fs), 'conferidos;', ruins, 'com problema')
