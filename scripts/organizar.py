"""Etapa 3. Categoria/Gênero/Título (Ano), como manda o CONTRATO.md do LPLIX.

python -B organizar.py J:              só simula -> organizar_plano.csv
python -B organizar.py J: --mover      executa (só com o ok do dono) -> movimentos.csv
python -B organizar.py J: --desfazer   devolve tudo ao lugar antigo
Nada é apagado nem sobrescrito e nada sai do HD: mover é só trocar de endereço. O que não é dos títulos fica onde está.
"""
import csv
from collections import Counter, defaultdict
from comum import *

FEITOS = AQUI / 'movimentos.csv'


def casa(t):
    return Path(rel(BASE)) / t['tipo'] / t['genero'] / f"{limpo(t['titulo'])} ({t['ano']})"


def planeja(P, inv):
    """[(de, para)] relativos ao HD, sobras e avisos."""
    P = [t for t in P if t['situacao'] == 'ok']
    lingua = {l['p']: l['idioma'] for l in inv['legendas']}
    dono = {v['p']: i for i, t in enumerate(P) for v in t['videos']}
    todos_videos = {v['p'] for v in inv['videos']}
    base = Path(rel(BASE))
    # pasta exclusiva: todos os vídeos dentro dela são do mesmo título
    donos = defaultdict(set)
    for a in todos_videos | {p + '/x' for p in inv['dvds']}:
        for d in Path(a).parents:
            donos[d].add(dono.get(a, -1))
    raizes, proibidas = {}, {Path('.'), base, *[base / c for c in CATEGORIAS]} | ({Path(PASTA), *Path(PASTA).parents} if PASTA else set())
    for a, i in dono.items():
        sobe = [d for d in Path(a).parents if d not in proibidas and donos[d] == {i}]
        if sobe:
            raizes[sobe[-1]] = i
    movs, avisos = {}, []
    for i, t in enumerate(P):
        novo = casa(t)
        temps = {v.get('temporada') for v in t['videos']}
        varias = t['tipo_tmdb'] == 'tv' and (len(temps) > 1 or t['tipo'] == 'Séries')
        lugar = lambda v: novo / f"Temporada {v['temporada']:02}" if varias and v.get('temporada') else novo / 'Especiais' if varias else novo
        minhas = [r for r, k in raizes.items() if k == i]
        arqs = {(Path(r) / f).relative_to(DISCO) for m in minhas for r, _, fs in os.walk(DISCO / m) for f in fs}
        for v in t['videos']:  # vídeo solto: leva só o que tem o nome dele
            p = Path(v['p'])
            if not any(m in p.parents for m in minhas):
                s = p.stem.lower()
                outros = [Path(o).stem.lower() for o in todos_videos if o != v['p'] and Path(o).parent == p.parent]
                arqs |= {x.relative_to(DISCO) for x in (DISCO / p).parent.iterdir() if x.is_file() and (x.stem.lower() == s or x.name.lower().startswith(s + '.'))
                         and not any(len(o) > len(s) and x.name.lower().startswith(o) for o in outros)}
        usadas = set()
        for v in t['videos']:
            p, c = Path(v['p']), lugar(v)
            movs[p] = c / p.name
            irmas = [a for a in arqs if a.suffix.lower() in LEGENDA and a.parent == p.parent and (a.stem.lower() == p.stem.lower() or a.name.lower().startswith(p.stem.lower() + '.'))]
            if len(t['videos']) == 1:  # filme de um arquivo: vale qualquer legenda da pasta dele
                irmas = [a for a in arqs if a.suffix.lower() in LEGENDA]
            nota = lambda a: ({'pt-br': 0, 'pt-pt': 1}.get(lingua.get(a.as_posix()), 2), a.suffix.lower() != '.srt', a.stem.lower() != p.stem.lower(), 'forced' in a.name.lower(), len(str(a)))
            irmas = [a for a in irmas if 'legendas anteriores' not in str(a).lower()]
            boas = sorted((a for a in irmas if lingua.get(a.as_posix(), '').startswith('pt')), key=nota)
            exata = next((a for a in irmas if a.stem.lower() == p.stem.lower() and a.suffix.lower() == '.srt'), None)
            fica = boas[0] if boas else exata
            if fica:
                movs[fica] = c / (p.stem + fica.suffix.lower())
                usadas.add(fica)
                if fica.suffix.lower() == '.sub' and fica.with_suffix('.idx') in arqs:
                    movs[fica.with_suffix('.idx')] = c / (p.stem + '.idx')
                if exata and exata != fica:
                    movs[exata] = c / 'Legendas anteriores' / exata.name
        for a in arqs - set(movs):
            m = next((m for m in sorted(minhas, key=lambda x: -len(x.parts)) if m in a.parents), None)
            r = a.relative_to(m) if m else Path(a.name)
            movs[a] = novo / r if r.parts[0] in ('LPLIX', 'Extras', 'Legendas anteriores') else novo / 'Extras' / r
    usado = Counter()
    for a, b in list(movs.items()):  # dois arquivos com o mesmo destino: numera, nunca junta
        k = str(b).lower()
        usado[k] += 1
        if usado[k] > 1:
            movs[a] = b.with_name(f'{b.stem} ({usado[k]}){b.suffix}')
    movs = {a: b for a, b in movs.items() if a != b}
    return movs, avisos


def aplica(mapa):
    """Leva os caminhos novos para o inventário e o plano."""
    m = {a.as_posix() if isinstance(a, Path) else a: b.as_posix() if isinstance(b, Path) else b for a, b in mapa}
    inv, P = le(AQUI / 'inventario.json'), plano()
    for k in ('videos', 'legendas'):
        for x in inv[k]:
            x['p'] = m.get(x['p'], x['p'])
    for t in P:
        for v in t['videos']:
            v['p'] = m.get(v['p'], v['p'])
    for arq, k in (('videos.jsonl', 'videos'), ('legendas.jsonl', 'legendas')):
        todos = {x['p']: x for x in linhas(AQUI / arq)}
        novos = {m.get(p, p): {**x, 'p': m.get(p, p)} for p, x in todos.items()}
        grava(AQUI / arq, ''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in novos.values()))
    grava(AQUI / 'inventario.json', inv)
    grava(AQUI / 'plano.json', P)


def pastas_vazias(origens):
    """Tira só as pastas de origem que ficaram vazias (rmdir falha se houver qualquer coisa dentro)."""
    n = 0
    for d in sorted({q for o in origens for q in Path(o).parents if q != Path('.')}, key=lambda x: -len(x.parts)):
        try:
            (DISCO / d).rmdir()
            n += 1
        except OSError:
            pass
    return n


def main():
    if '--desfazer' in sys.argv:
        T, volta, fica = trava(), [], []
        for a, b in reversed(list(csv.reader(FEITOS.open(encoding='utf-8-sig'), delimiter=';'))) if FEITOS.exists() else []:
            if (DISCO / b).exists() and not (DISCO / a).exists():
                (DISCO / a).parent.mkdir(parents=True, exist_ok=True)
                os.rename(DISCO / b, DISCO / a)
                volta.append((b, a))
            else:
                fica.append((a, b))
        aplica(volta)
        if FEITOS.exists():
            os.replace(FEITOS, AQUI / f'movimentos_desfeitos_{int(time.time())}.csv')
        return print(len(volta), 'arquivos devolvidos;', len(fica), 'não puderam voltar;', pastas_vazias([b for b, _ in volta]), 'pastas vazias tiradas', *fica[:20])
    P, inv = plano(), le(AQUI / 'inventario.json')
    movs, avisos = planeja(P, inv)
    sumiram = [str(a) for a in movs if not (DISCO / a).exists()]
    ocupado = [str(b) for b in movs.values() if (DISCO / b).exists() and b not in movs]
    longo = [str(b) for b in movs.values() if len(str(DISCO / b)) > 255]
    grande = [a for a in movs if a.suffix.lower() in VIDEO]
    with (AQUI / 'organizar_plano.csv').open('w', encoding='utf-8-sig', newline='') as f:
        csv.writer(f, delimiter=';').writerows([('de', 'para'), *sorted((a.as_posix(), b.as_posix()) for a, b in movs.items())])
    print(len([t for t in P if t['situacao'] == 'ok']), 'títulos;', len(movs), 'arquivos mudam de lugar;', len(grande), 'vídeos')
    print('sem decisão, ficam onde estão:', sum(t['situacao'] not in ('ok', 'ignorar') for t in P), '| ignorados:', sum(t['situacao'] == 'ignorar' for t in P))
    print('BASE:', BASE, '| plano completo:', AQUI / 'organizar_plano.csv')
    ruim = False
    for nome, l in (('sumiram desde o inventário', sumiram), ('destino já ocupado', ocupado), ('caminho longo demais', longo)):
        if l:
            ruim = True
            print(f'{nome}: {len(l)}', *l[:10], sep='\n   ')
    if '--mover' not in sys.argv:
        return print('SIMULAÇÃO: nada foi movido.')
    if ruim:
        sys.exit('PARADO: resolva os itens acima antes de mover.')
    T, feitos, erros = trava(), [], 0
    with FEITOS.open('a', encoding='utf-8-sig' if not FEITOS.exists() else 'utf-8', newline='') as f:
        w = csv.writer(f, delimiter=';')
        for a, b in movs.items():
            try:
                (DISCO / b).parent.mkdir(parents=True, exist_ok=True)
                os.rename(DISCO / a, DISCO / b)  # no Windows falha se o destino existir
                w.writerow((a.as_posix(), b.as_posix()))
                f.flush()
                feitos.append((a, b))
            except OSError as e:
                if not DISCO.exists():
                    print('O HD caiu no meio. O que já mudou está em movimentos.csv.')
                    break
                erros += 1
                print('ERRO', a, e.strerror)
    aplica(feitos)
    print('movidos:', len(feitos), '| erros:', erros, '| pastas vazias tiradas:', pastas_vazias([a for a, _ in feitos]))
    print('vídeos fora do lugar:', [v['p'] for t in do_plano() for v in t['videos'] if not (DISCO / v['p']).exists()][:10])


if __name__ == '__main__':
    main()
