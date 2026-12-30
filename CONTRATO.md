# LPLIX: contrato entre as partes

O LPLIX é um "Netflix pessoal" para TV box Android. Lê um HD externo, mostra o catálogo no layout Vitrine e abre os vídeos no VLC. Tudo em português do Brasil.

Regra fixa de texto: **em português não se usa vírgula antes de "e"**. Vale para telas, dados e documentos.

## 1. Pastas no HD
`BASE` é a pasta que contém `Filmes`, `Séries`, `DESENHOS`, `Shows` ou `Outros` (o app a procura até 2 níveis abaixo da raiz). Um HD com uma categoria só também serve, desde que ela tenha algum título com a pasta `LPLIX`. Um título é qualquer pasta que tenha a subpasta `LPLIX` com `ficha.json`:

    BASE/Filmes/<Gênero>/<Título> (<Ano>)/LPLIX/
        ficha.json    dados do TMDB, IMDb e Rotten (gravados por script)
        textos.json   textos próprios do LPLIX (opcional, item 3)
        capa.jpg      vertical, 780 px de largura
        fundo.jpg     horizontal, 1280 px (opcional)
        trailer.mp4   (opcional)   trailer.srt (opcional)
        trailer-t01.mp4, trailer-t01.srt …   séries: um por temporada (opcional)
        sinopse.txt

Séries e desenhos seguem a mesma lógica:

    BASE/Séries/<Gênero>/<Título> (<Ano>)/Temporada 01/…   e LPLIX/ na pasta do título
    BASE/DESENHOS/<Gênero>/<Título> (<Ano>)/…              temporada única fica na raiz do título

Na raiz do título (ou da temporada) ficam só os vídeos, a legenda ativa com o nome do vídeo e, quando houver, `Legendas anteriores`. O resto (nfo, zip, legendas de outras versões, imagens, propaganda) fica em `Extras/`. Episódio fora de temporada fica em `Filmes/` ou `Especiais/`.

Vídeos de propaganda ou de amostra nunca aparecem: o app só mostra os listados em `ficha.videos`.

## 2. ficha.json
Exemplo: `INTERFACE/www/demo/catalogo.js`. **Agentes de IA não leem os textos do TMDB** (sinopse, frase, sinopses de episódio): as condições do TMDB proíbem. Para programar, ver só as chaves e os tipos, por script. Séries têm trailer por temporada: quando `trailer` é `null`, o botão Trailer usa o da primeira temporada que tiver. A aba Episódios mostra o trailer de cada temporada. Qualquer campo pode ser `null` ou lista vazia. Principais:
`titulo, titulo_original, tipo ("Filmes"|"Séries"|"Desenhos"), ano, estreia, frase, sinopse, enredo_completo{texto,fonte,pode_revelar_o_final}, generos[], genero_pasta, paises[], idioma_original, duracao_min, classificacao_br, avaliacoes{tmdb{nota,votos}, imdb{nota,votos}, rotten_tomatoes{critica,medido_em,link}}, criacao[], equipe{cargo em inglês:[nomes]}, elenco[{nome,personagem}], produtoras[], emissoras[], orcamento_usd, bilheteria_usd, palavras_chave[], ids{tmdb,imdb}, videos[{arquivo (relativo à BASE), mb, segundos, video, largura, altura, audios[], legendas_internas[], legenda_srt, temporada?, episodio?, rotulo?}], temporadas[{numero,nome,trailer (igual ao do título ou null),episodios[{numero,titulo,sinopse,minutos,exibido}]}], trailer{arquivo,fonte,idioma,legenda (nome do .srt ou null),altura}, coletado_em, renovar_ate, credito`

O crédito do TMDB precisa aparecer na tela "Sobre".

## 3. textos.json (escrito a partir da Wikipédia, nunca do TMDB)
    {
     "chave": "movie-990001",
     "gancho": "uma frase de até 110 caracteres",
     "historia": ["2 a 4 parágrafos, 130 a 260 palavras no total, sem contar o final"],
     "final": ["1 ou 2 parágrafos com o desfecho"] ou null,
     "bastidores": ["3 a 6 fatos, até 220 caracteres cada"],
     "repare": ["2 a 4 coisas para notar ao assistir"],
     "recepcao": "como foi recebido, até 300 caracteres" ou null,
     "exclusiva": {"titulo": "nome da aba, até 22 caracteres", "itens": [["rótulo até 26", "texto até 120"], "3 a 6 itens"]},
     "temas": ["3 a 6, minúsculos"], "clima": ["2 ou 3 adjetivos"], "lugar": "onde se passa", "epoca": "quando se passa",
     "visual": {"fundo": "#hex escuro", "destaque": "#hex", "texto_destaque": "#hex legível sobre destaque", "painel": "#hex escuro", "fonte": "uma da lista"},
     "fontes": ["endereços da Wikipédia usados"]
    }
Fontes possíveis: `condensada, serifada, cartaz, manuscrita, futurista, gotica, maquina, moderna`.

## 4. Interface (HTML) e app (Android)
A interface é um site local dentro do APK (`assets/www/index.html`) num WebView. Navegação só pelas setas, OK e Voltar do controle. Tela de 1920x1080, também correta em 1280x720.

**Interface chama** `window.LplixNativo` (parâmetros e retornos em texto; objetos em JSON):
- `pedirCatalogo()`
- `procurarHd()`; `escolherPasta()`; `sair()`
- `tocar(json)` com `{titulo_id, chave, arquivo, titulo, posicao_ms, tipo: "video"|"trailer"}`; `arquivo` relativo à BASE
- `lerHistorico()` devolve `{ "<chave>": {arquivo, posicao_ms, duracao_ms, visto, manual, em} }` (chave no item 5)
- `marcarVistos(json)` com `{visto, itens: [{chave, arquivo, duracao_ms}]}`, tudo em uma gravação só; `esquecerPosicao(chave, arquivo)`
- `lerPreferencias()` / `gravarPreferencias(json)`
- `versao()`

**App chama** `window.LPLIX`:
- `aoMudarEstado(obj)` com `{estado: "procurando"|"sem_hd"|"sem_permissao"|"lendo"|"pronto"|"erro", feito, total, mensagem, hd}`
- `aoReceberCatalogo(obj)` com `{hd: {id, nome}, titulos: [{id, pasta, ficha, textos|null, tem_capa, tem_fundo, tem_trailer, trailers: [nomes dos arquivos de trailer]}]}`; `id` é a pasta relativa à BASE
- `aoVoltarDoVideo(obj)` com `{titulo_id, arquivo, tipo, posicao_ms, duracao_ms, visto}`
- `aoVoltar()` devolve `true` se a interface tratou o botão Voltar; `false` se já está no início

Imagens: `https://lplix.local/img/<encodeURIComponent(id)>/capa.jpg` (ou `fundo.jpg`), atendidas pelo app. A página em si é servida em `https://lplix.local/www/index.html`.

Visto = passou de 92% da duração. "Continuar" aparece entre 2 minutos e 92%.
Sem `window.LplixNativo`, a interface entra em modo demonstração, com dados de `demo/`.

## 5. Assistidos
1. O sistema marca sozinho: assistido por inteiro, assistido em parte ou não assistido.
2. A pessoa também marca à mão, para o que já viu antes de o app existir.
3. A marcação manual vale para um filme ou vídeo sozinho ou para a série ou desenho inteiro.

**Como funciona:** marca automática acima de 92%, "Continuar" entre 2 minutos e 92%, "Já vi"/"Desmarcar" por episódio, marcar o título inteiro com confirmação e filtro "Situação" (Não visto, Em andamento, Visto).

**Também:**
- Marcar uma temporada inteira.
- Modo de marcação em lote: percorrer a grade e marcar vários títulos com um botão, sem abrir cada um.
- Guardar se a marca foi manual ou automática. A manual não entra como "visto agora" nos recentes, mas conta nas sugestões.

**Lote:** botão "Marcar vistos" no alto da página inicial e das grades. OK marca ou desmarca cada capa e nada é gravado até "Concluir" ou Voltar.

**ISO de DVD ou Blu-ray (1.1.0):** entra em `videos[]` como qualquer arquivo e é reconhecida pela extensão `.iso` (acima de 9000 MB, a tela diz Blu-ray). O botão vira "Abrir DVD" e o VLC mostra o menu do disco. O app tenta primeiro o caminho real (`file://`), por isso o VLC precisa ter permissão para ler o HD. Disco não tem "continuar de onde parou" nem marca automática: só a manual.

**Chave do histórico:** `movie-<tmdb>` (filme), `movie-<tmdb>-p<n>` (filme em partes) ou `tv-<tmdb>-t<temporada>-e<episódio>`. Sem id do TMDB ou com número repetido, a chave é o caminho. O caminho também fica gravado como reserva. Assim a marca continua valendo quando a pasta muda de lugar. As notas de 1 a 5 seguem a mesma ideia. O histórico continua separado por HD.
