# Achar e baixar legendas

`legendas_api.py` usa a API oficial do OpenSubtitles.com. Cada pessoa usa a própria chave e a própria conta.

## Credenciais
A própria pessoa cria a conta e a chave e as grava com `preparar.py chaves`: `primeiros-passos.md`, itens 3 e 4. O Claude não cria a conta, não pede a senha na conversa e não abre o arquivo.

## Ordem de preferência
1. **Português do Brasil.** Entre várias: arquivo idêntico, mesma versão (BluRay, WEB, DVD), mesmo fps, nota e downloads.
2. **Português de Portugal**, para adaptar.
3. **A mais bem avaliada** em inglês, espanhol, francês, italiano ou alemão, para traduzir. A nota é ponderada pelo número de votos.

Ficam de fora traduções automáticas, legendas só de trechos estrangeiros e as que têm número de discos diferente do vídeo.

## Passos
1. `legendas.py J: situacao` e depois `legendas_api.py J: buscar`.
2. **Portão:** mostrar a lista (título, idioma, nota, versão) e baixar só com o ok. Um ok vale para a lista mostrada.
3. `legendas_api.py J: baixar`, depois `legendas.py J: instalar`. O texto é conferido: idioma errado ou sincronia sem medida segura vira "REVER" e nada é gravado.
4. Rodar `baixar` e `instalar` de novo pega a próxima candidata, até 3 por vídeo.
5. O que veio em outro idioma: `adaptar-e-traduzir.md`.

O serviço tem limite diário de downloads. Quando ele acaba, o script para e continua no dia seguinte. Não contornar o limite.

**Legenda que você já tem:** acrescente em `<estado>/baixadas.json` `{"video": "<caminho igual ao de falta_baixar.json>", "arquivo": "C:/.../x.zip", "dentro": "CD1", "idioma": "pt-br", "site": "manual 1"}` e rode `instalar`. O `.zip` é lido sem ser extraído.
