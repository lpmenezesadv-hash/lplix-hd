# lplix-hd

Skill para o [Claude Code](https://code.claude.com/docs) que organiza um HD externo de filmes, séries e desenhos e o deixa pronto para assistir na TV box com o [LPLIX](https://github.com/lpmenezesadv-hash/lplix).

Ela também conduz os primeiros passos: o que instalar, como criar a conta e a chave do TMDB e do OpenSubtitles.com e como conferir se está tudo certo.

## O que ela faz
1. **Lê o HD** e lista vídeos, legendas, arquivos incompletos e suspeitos.
2. **Identifica** cada título pelo nome, ano e duração.
3. **Organiza** em `Categoria/Gênero/Título (Ano)`, só depois do seu ok. Dá para desfazer.
4. **Cuida das legendas:** aproveita as que você tem, busca em português do Brasil e confere a sincronia pelo áudio. Se não houver, pega a mais bem avaliada em outro idioma e traduz.
5. **Cria as fichas:** capa, elenco, notas, sinopse e curiosidades com fonte.
6. **Trailers:** mostra os links e legenda os arquivos que você já tem. Não baixa vídeos.
7. **Entrega no HD** com um relatório do que ficou pronto e do que falta.

Ela não traz nem indica onde obter filmes e nunca apaga nada seu.

## Instalar
Você precisa de Windows, [Git](https://git-scm.com/download/win), Claude Code e Python 3.12 ou mais novo. No PowerShell:

```powershell
git clone https://github.com/lpmenezesadv-hash/lplix-hd.git "$env:USERPROFILE\.claude\skills\lplix-hd"
```

Depois abra o Claude Code e escreva: **"me ajuda a configurar o lplix-hd"**. Ele guia você pelas contas, chaves e programas. Para fazer sozinho, siga os [primeiros passos](references/primeiros-passos.md).

Com tudo pronto: **"organiza o HD J: para o LPLIX"**.

Para atualizar:

```powershell
git -C "$env:USERPROFILE\.claude\skills\lplix-hd" pull
```

## Suas chaves
Cada pessoa usa as próprias. Você as digita no seu terminal com `scripts/preparar.py chaves`, sem passar pela conversa. Elas ficam só no seu computador.

## Situação
- Os scripts nasceram de um uso real, mas esta versão pública ainda não foi rodada em um HD inteiro. Comece por uma pasta, como `J:/Teste`.
- A busca de legendas pela API foi testada só com respostas simuladas.
- Achou um problema? Abra uma issue, sem colar chaves nem caminhos pessoais.

## Testes
Não precisam de HD, chaves nem internet. O de trailers usa o ffmpeg.

    python -B testes/testar_preparar.py
    python -B testes/testar_legendas.py
    python -B testes/testar_trailers.py

## Créditos
Este projeto usa o TMDB e as APIs do TMDB, mas não é endossado, certificado nem aprovado pelo TMDB. Uso não comercial. Não redistribua os dados baixados.
Textos da Wikipédia: CC BY-SA. Notas: conjuntos de dados não comerciais do IMDb. Legendas: OpenSubtitles.com.

## Licença
Copyright (C) 2026 os autores do LPLIX. Código sob a [GPL-3.0](LICENSE), só nesta versão, sem nenhuma garantia. O formato dos arquivos está no [CONTRATO.md](CONTRATO.md), copiado do repositório do app.
