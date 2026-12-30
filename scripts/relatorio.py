"""Etapa 7. Conferência final e relatório para o dono.

python -B relatorio.py J: andamento   em que pé está cada etapa (não escreve nada)
python -B relatorio.py J: conferir    pastas, fichas, trailers, textos e legendas contra o CONTRATO.md
python -B relatorio.py J: gravar      BASE/RELATÓRIO LPLIX/RELATÓRIO LPLIX.txt
"""
from collections import Counter
from datetime import date
from comum import *


def andamento():
    inv, P = le(AQUI / 'inventario.json'), plano()
    ok = do_plano()
    n = lambda f: len({x['p'] for x in linhas(AQUI / f)})
    r = Counter(x['r'].split(':')[0] for x in {y['p']: y for y in linhas(AQUI / 'leg_existentes.jsonl')}.values())
    tr = [f for f in TITULOS.glob('*/trailer*.mp4')]
    print(f"""HD {NOME} ({LETRA}:) | BASE {BASE} | estado {AQUI}
1 inventário     {len(inv.get('videos', []))} vídeos, {len(inv.get('legendas', []))} legendas
2 identificação  {dict(Counter(t['situacao'] for t in P))}
3 organização    {sum(1 for t in ok if all(BASE in (DISCO / v['p']).parents for v in t['videos']))} de {len(ok)} títulos no lugar
4 legendas       a baixar {len(le(AQUI / 'falta_baixar.json', []))}; instaladas {n('leg_feitas.jsonl')}; a rever {n('leg_rever.jsonl')}; já existentes {dict(r)}; auditadas {n('leg_auditoria.jsonl')}
5 fichas         {len(list(TITULOS.glob('*/ficha.json')))} de {len(ok)}; textos próprios {len(list((AQUI / 'TEXTOS').glob('*.json')))}
6 trailers       {len(tr)} baixados, {sum(f.with_suffix('.srt').exists() for f in tr)} com legenda à parte
7 entregues      {len(list(BASE.glob('*/*/*/LPLIX/ficha.json'))) if BASE.exists() else 0} títulos com ficha no HD""")


def confere():
    c, p = Counter(), []
    for f in sorted(BASE.glob('*/*/*/LPLIX/ficha.json')):
        d, L, t = le(f), f.parent, f.parents[1]
        c[f.parents[3].name] += 1
        if not d['videos']:
            p.append(f'sem vídeos na ficha: {t.name}')
        for v in d['videos']:
            a = BASE / v['arquivo']
            c['vídeos'] += 1
            if not a.exists() or t not in a.parents:
                p.append(f'vídeo fora do lugar: {a}')
            else:
                s = ativa(a)
                c['legenda ao lado'] += bool(s)
                if bool(s) != v['legenda_srt']:
                    p.append(f'ficha desatualizada (rodar entregar): {t.name}')
        for k in ('capa.jpg', 'textos.json', 'sinopse.txt'):
            if not (L / k).exists():
                p.append(f'{t.name}: sem {k}')
        trs = [x for x in [d.get('trailer')] + [s.get('trailer') for s in d.get('temporadas') or []] if x]
        c['trailers'] += len(trs)
        if not trs:
            c['sem trailer (opcional)'] += 1
        p += [f'{t.name}: falta {k}' for x in trs for k in (x['arquivo'], x.get('legenda')) if k and not (L / k).exists()]
        if d.get('genero_pasta') != t.parent.name:
            p.append(f'{t.name}: gênero da ficha diferente da pasta')
        nossos = {BASE / v['arquivo'] for v in d['videos']}
        for x in t.iterdir():
            if x.is_file() and x not in nossos and x.suffix.lower() not in LEGENDA:
                p.append(f'arquivo solto: {x}')
            if x.is_dir() and x.name not in ('LPLIX', 'Extras', 'Legendas anteriores', 'Filmes', 'Especiais') and not x.name.startswith('Temporada '):
                p.append(f'subpasta fora do padrão: {x}')
    for cat in CATEGORIAS:
        for t in BASE.glob(f'{cat}/*/*'):
            if t.is_dir() and not (t / 'LPLIX/ficha.json').exists():
                p.append(f'sem ficha: {t}')
    return dict(c), list(dict.fromkeys(p))


def gravar():
    inv, P = le(AQUI / 'inventario.json'), plano()
    c, p = confere()
    F, E = {x['p']: x for x in linhas(AQUI / 'leg_feitas.jsonl')}, {x['p']: x for x in linhas(AQUI / 'leg_existentes.jsonl')}
    R = {x['p']: x for x in linhas(AQUI / 'leg_rever.jsonl') if x['p'] not in F}
    A = {x['p']: x['r'] for x in linhas(AQUI / 'leg_auditoria.jsonl')}
    o = [f'RELATÓRIO LPLIX: {NOME} ({date.today():%d/%m/%Y})', '=' * 60, '', 'Resumo: ' + '; '.join(f'{k} {v}' for k, v in c.items())]

    def parte(t, l):
        o.extend(['', f'{t}: {len(l)}', ''] + ['- ' + x for x in l])
    parte('1) SEM LEGENDA EM PT-BR', [f"{f['titulo']} ({f['ano']}): {f['tem']}. {f['video']}" for f in le(AQUI / 'falta_baixar.json', []) if f['video'] not in F])
    parte('2) LEGENDAS INSTALADAS', [f"{x['p']}\n    {x['idioma']} | {x['origem']} | correção: {x['tipo']} | auditoria: {A.get(x['p'], 'não feita')}" for x in F.values()])
    parte('3) LEGENDAS QUE PRECISAM DE REVISÃO', [f"{x['p']} ({x['r']})" for x in R.values()] + [f"{x['p']} ({x['r']})" for x in E.values() if x['r'] not in ('EM SINCRONIA', 'CORRIGIDA')]
          + [f'{k} (auditoria: {r})' for k, r in A.items() if r != 'OK'])
    parte('4) LEGENDAS QUE JÁ EXISTIAM E FORAM CORRIGIDAS', [f"{x['p']} ({x['tipo']}; auditoria: {A.get(x['p'], 'não feita')})" for x in E.values() if x['r'] == 'CORRIGIDA'])
    o.append(f"\nJá estavam em sincronia: {sum(x['r'] == 'EM SINCRONIA' for x in E.values())}")
    parte('5) ESPERANDO DECISÃO (não foram movidos)', [f"[{t['situacao']}] {t['videos'][0]['p']}: {t.get('motivo')}" for t in P if t['situacao'] not in ('ok', 'ignorar')])
    parte('6) DEIXADOS ONDE ESTÃO', [f"{t['videos'][0]['p']}: {t['motivo']}" for t in P if t['situacao'] == 'ignorar'] + [f'{d} (DVD em pasta VIDEO_TS)' for d in inv.get('dvds', [])])
    parte('7) VÍDEOS INCOMPLETOS OU QUE NÃO ABREM', [f"{v['p']} ({v['vazio']}/24 pontos vazios)" if v['vazio'] else v['p'] for v in inv['videos'] if v['vazio'] or not v['segundos']])
    parte('8) EXECUTÁVEIS (não abrir)', inv.get('perigo', []))
    parte('9) CONFERÊNCIA DO CATÁLOGO', p)
    o += ['', "As legendas trocadas foram guardadas em 'Legendas anteriores', ao lado do vídeo.", 'A sincronia é medida pela voz no áudio; os filmes não foram assistidos.']
    d = BASE / 'RELATÓRIO LPLIX' / 'RELATÓRIO LPLIX.txt'
    d.parent.mkdir(parents=True, exist_ok=True)
    grava(d, b'\xef\xbb\xbf' + '\n'.join(o).replace('\n', '\r\n').encode('utf-8'))
    print(d, '|', c, '|', len(p), 'observações')


if __name__ == '__main__':
    x = sys.argv[1] if len(sys.argv) > 1 else ''
    if x == 'andamento':
        andamento()
    elif x == 'conferir':
        c, p = confere()
        print(c, f'| {len(p)} observações', *p[:80], sep='\n  ')
    elif x == 'gravar':
        gravar()
    else:
        sys.exit(__doc__)
