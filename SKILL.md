---
name: lplix-hd
description: Prepara um HD de vídeos para o LPLIX - organiza as pastas, acha e sincroniza legendas em português do Brasil (ou traduz a mais bem avaliada), cria fichas e capas e legenda os trailers que a pessoa já tem. Também guia a configuração inicial - programas, conta e chave do TMDB e do OpenSubtitles. Use quando pedirem para configurar o lplix-hd, criar a chave do TMDB para o LPLIX, organizar um HD para o LPLIX, continuar um HD ou só arrumar as legendas dele.
---

# Skill lplix-hd: preparar um HD inteiro para o LPLIX

O LPLIX é um catálogo pessoal de filmes para TV box. Esta skill recebe um HD e o deixa pronto para o aplicativo: pastas organizadas, legendas em português do Brasil sincronizadas, fichas, capas, trailers e relatório. O formato que o app lê está em `CONTRATO.md`, nesta pasta; em caso de dúvida, ele manda.

**Como pedir:** "roda o LPLIX no HD J:", "organiza o HD F: para o LPLIX", "continua o HD J:", "só as legendas do HD J:". Sem dizer o HD, perguntar qual. Pode ser só uma pasta: `J:/1080p`.

## Como rodar
    cd "<pasta desta skill>/scripts"
    python -B relatorio.py J: andamento

Todo script recebe o HD primeiro e retoma de onde parou. O `--help` é o texto do começo de cada arquivo. O estado fica em `C:\Users\<usuário>\lplix-hds\<nome>-<série>\` (abaixo, "estado"), fora do HD. Ele reconhece o HD mesmo se a letra mudar.
**Começar sempre pelo `andamento`**: se já houver trabalho, continuar, não recomeçar. Etapas longas (inventário, conferir, transcrever, baixar) rodam em segundo plano; `--min N` limita o tempo.

## Primeira vez neste computador
Rodar `python -B preparar.py`, que não precisa de HD. Se faltar algo obrigatório, conduzir a pessoa por `references/primeiros-passos.md`, um passo por vez. No fim, rodar de novo. Instalar programas só com o ok dela. **Quem cria conta, aceita termos e digita chaves é a pessoa**, no terminal dela, com `preparar.py chaves`. Nunca pedir chave na conversa, nunca abrir `tmdb.txt` nem `opensubtitles.json`.

## Etapas
| # | Comando | O que faz | Portão |
|---|---|---|---|
| 0 | `preparar.py` (sem HD) | confere programas e chaves | a pessoa digita as chaves |
| 1 | `inventario.py J: [--base X] [--pular "Shows,DVDs"]` | lê vídeos, legendas, incompletos e executáveis | |
| 2 | `identificar.py J:` | acha título, ano e gênero | Claude revisa |
| 3 | `organizar.py J:` e depois `--mover` | Categoria/Gênero/Título (Ano) | **ok do dono** |
| 4 | `legendas.py J: situacao`, `quadros`, `internas`, `instalar`, `conferir`, `auditar` | legendas pt-br em sincronia | |
| 4A | `legendas_api.py J: buscar`, `baixar` | acha em pt-br ou a mais bem avaliada | **ok para baixar** |
| 4B | `traducao.py J: marcas`, `estrangeiras`, `exportar`, `aplicar`, `ouvir` | adapta de Portugal ou traduz | |
| 5 | `fichas.py J: dados`, `fontes`, `validar` | ficha, capa, notas e textos próprios | |
| 6 | `trailers.py J: links`, `registrar`, `transcrever`, `montar` | mostra os links e legenda os trailers que o dono já tem | |
| 7 | `fichas.py J: entregar`, `relatorio.py J: conferir`, `gravar` | põe tudo no HD e confere | |

As etapas 5 e 6 não usam o HD e podem correr ao mesmo tempo que a 4.

### 1. Inventário
Confirmar com o dono as pastas que não são filme nem série. O contrato só tem Filmes, Séries e DESENHOS: **shows, cursos, vídeos de família e DVDs em VIDEO_TS ficam onde estão** (usar `--pular`). A BASE é achada sozinha quando o HD já tem títulos do LPLIX; senão é `<HD>/Diversos`. **ISO de DVD ou Blu-ray** entra como vídeo e ganha pasta e ficha; o app abre o menu do disco no VLC. A etapa de legendas pula as ISOs, porque a legenda está no menu. ISO protegida ou ilegível aparece em "não abrem" e cai nas dúvidas. ISO que não é de filme só é listada. Avisar logo dos vídeos incompletos: não vale procurar legenda para eles.

### 2. Identificação (revisão do Claude, sempre)
O script só dá como certo o que bate em nome, ano e duração. Ler as duas listas inteiras:
- **Certos:** conferir se o título condiz com o nome do arquivo e corrigir o gênero. O palpite de gênero é mecânico. `Biográfico`, `Samurai e Artes Marciais` e a separação entre Ação, Aventura e Policial dependem de julgamento. Usar só os gêneros de `GENEROS` em `comum.py`.
- **Dúvidas:** resolver em `revisao.json` (formato no cabeçalho do script) e rodar de novo. Versão estendida costuma cair aqui pela duração: confirmar com o mesmo código. Se restar dúvida real, perguntar ao dono.
- **Duas versões:** o dono decide qual fica. Nada é movido até lá.
- Séries e desenhos: conferir se a numeração do arquivo segue a do TMDB. Coleção sem temporada usa `"ordem": true`, só depois de conferir alguns episódios.

### 3. Organização
Rodar a simulação, ler `organizar_plano.csv` e mostrar ao dono: quantos títulos, exemplos do antes e depois, o que fica parado e o tamanho da mudança. Só com o ok, `--mover`. Desfaz com `--desfazer`. Nada é apagado. Se o dono quiser pular esta etapa, as legendas funcionam sem ela; fichas e trailers não têm onde entrar.

### 4. Legendas
1. `situacao`. 2. `quadros` e olhar cada folha: legenda gravada na imagem entra em `imagem.json` e sai da lista. 3. `internas`. 4. `legendas_api.py J: buscar`, mostrar a lista e, com o ok, `baixar`: `references/baixar-legendas.md`. 5. `instalar`. 6. `conferir` sem `--gravar`, ver o que seria corrigido, depois com `--gravar`. 7. `auditar`: tudo o que deu ERRO volta para revisão, nunca é dado como pronto. 8. `situacao` de novo.
- Filmes dublados: pastas em `sem_legenda` do `config.json` (padrão "cinema em casa") ficam de fora.
- Sem legenda pt-br, entra a mais bem avaliada em outro idioma e a 4B traduz (`traducao.py J: estrangeiras`).
- 4B: `references/adaptar-e-traduzir.md`. Duas passadas por agentes diferentes. Tradução só do que não existe em português.

### 5. Fichas e textos
`dados`, depois `fontes`. Os textos próprios (`<estado>/TEXTOS/<chave>.json`) são escritos por agentes que leem **só** `<estado>/FONTES_WIKI/<chave>.txt`, seguindo `references/escrever-textos.md` e depois `references/revisar-textos.md`. `validar` até zerar. Os que já existem de outro HD são reaproveitados.

### 6. Trailers (opcional)
Esta skill **não baixa vídeos do YouTube**: os termos do serviço proíbem. Não usar yt-dlp nem outro programa para isso, mesmo que esteja instalado.
`links` lista os trailers que o TMDB indica, com o endereço para assistir. Quem já tiver o arquivo do trailer põe em `<estado>/trailers_meus/` com o nome mostrado e roda `registrar`. Depois `transcrever`, traduzir conforme `references/traduzir-trailers.md` (entrada `<estado>/trailers_falas`, saída `<estado>/trailers_traducoes`) e `montar`. Sem trailer, o app só não mostra o botão.

### 7. Entrega
`entregar`, `inventario`, `conferir`, `gravar`. Entregar de novo sempre que legenda, trailer ou texto mudar. O relatório fica em `BASE/RELATÓRIO LPLIX/`. No fim, dizer ao dono: o que ficou pronto, o que não tem legenda, o que espera decisão e o que não foi conferido.

## Travas
- Nunca apagar nada do dono. Exclusão só com pedido dele, item por item, sabendo que não tem volta.
- Uma etapa pesada por vez em cada HD (o script trava sozinho). Se outra sessão estiver usando o HD, esperar.
- HD com erro de leitura ou que desliga: parar e avisar. Não insistir em disco doente.
- Não abrir `.exe` nem outros arquivos que o inventário listar como perigosos. Só listar.
- Os textos do TMDB (`ficha.json`, `sinopse.txt`) não são lidos por agente nem na conversa: as condições do TMDB proíbem.
- Captcha, login, conta e chaves: só o dono.
- Nada de dizer "100%" sem `conferir` e `auditar` rodados. Dizer o que ficou sem medida.
- Em todo texto em português, nunca vírgula antes de "e" na enumeração nem entre orações do mesmo sujeito.

## Tempo
O que demora é ler o áudio inteiro. Em um HD USB, um filme grande de 183 min levou perto de 4 minutos. Para os vídeos grandes em mkv e mp4, `conferir` tenta antes por amostras. Dar ao dono a previsão pelo ritmo medido naquele HD, não por chute.

## Precisa ter
Windows, Python 3.12 ou mais novo com os pacotes de `requirements.txt`, ffmpeg e o token do TMDB. A conta do OpenSubtitles.com só é necessária para baixar legendas. Com placa NVIDIA e torch a transcrição é bem mais rápida. O `preparar.py` confere tudo.
