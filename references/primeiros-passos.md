# Primeiros passos: do zero ao HD pronto

Para o Claude: conduza um passo por vez, espere a pessoa dizer que terminou e confira com `preparar.py`. **Não crie conta, não aceite termos e não peça nem leia chave ou senha.** Se a pessoa colar uma chave na conversa, avise para trocá-la no site e usar `preparar.py chaves`. Os sites mudam: se um menu não estiver onde o guia diz, peça que a pessoa descreva a tela, sem inventar.

## 1. Programas
1. **Python 3.12 ou mais novo:** https://www.python.org/downloads/. Na instalação, marque a opção de pôr o Python no PATH.
2. **ffmpeg:** `winget install Gyan.FFmpeg`. Depois abra um terminal novo.
3. **Pacotes**, na pasta da skill: `python -m pip install -r requirements.txt`.
4. **Placa NVIDIA (opcional):** o torch com CUDA deixa a transcrição bem mais rápida. O comando certo para o seu computador está em https://pytorch.org/get-started/locally/.

Os modelos de voz são baixados sozinhos no primeiro uso e ocupam alguns GB.

## 2. Conta e chave do TMDB (obrigatório)
É de onde vêm título, ano, elenco e capas. É grátis para uso não comercial, com crédito ao TMDB.
1. Crie a conta em https://www.themoviedb.org/signup e confirme o e-mail, se for pedido.
2. No computador, porque o cadastro da chave não foi feito para celular, abra https://www.themoviedb.org/settings/api. Também dá para chegar por Configurações da conta > API.
3. Peça uma chave de uso pessoal, leia os termos e preencha o formulário com os seus dados e uma descrição verdadeira, como "catálogo pessoal dos meus filmes, sem fins comerciais".
4. A página mostra duas credenciais. A skill usa o **Token de Leitura da API** (API Read Access Token), que é o texto bem longo. A "Chave da API", curta, não serve aqui.

**Atenção:** os termos do TMDB restringem o uso dos dados com inteligência artificial. Por isso a skill não deixa o Claude ler as sinopses do TMDB. Só título, ano e gênero passam pela revisão dele. Não há confirmação do TMDB de que isso basta: leia os termos e, na dúvida, pergunte a eles.

## 3. Conta e chave do OpenSubtitles.com (para baixar legendas)
Sem ela, a skill ainda organiza o HD, cria as fichas e usa as legendas que você já tem.
1. Crie a conta em https://www.opensubtitles.com (o `.com`; o `.org` é outro site).
2. Já dentro da conta, abra https://www.opensubtitles.com/en/consumers e crie uma chave de API.
3. Guarde a chave, o usuário e a senha. Há um limite diário de downloads e a skill para quando ele acaba.

## 4. Gravar as chaves
A própria pessoa abre o PowerShell e roda:

```powershell
python -B "$env:USERPROFILE\.claude\skills\lplix-hd\scripts\preparar.py" chaves
```

Nada aparece na tela enquanto ela cola. As chaves ficam em `%USERPROFILE%\tmdb.txt` e `%USERPROFILE%\opensubtitles.json`, em texto comum e só neste computador. Não envie esses arquivos a ninguém nem os ponha na nuvem. Use no OpenSubtitles uma senha que não seja a de outros sites.

## 5. Conferir

```powershell
python -B "$env:USERPROFILE\.claude\skills\lplix-hd\scripts\preparar.py"
```

Ele não muda nada: diz o que está certo, o que falta e como resolver.

## 6. O HD
1. Tenha uma cópia do que não pode perder. A skill não apaga nada, mas nenhum HD é eterno.
2. Ligue o HD direto no computador e veja a letra dele no Explorador, como `J:`.
3. Antes de organizar tudo, confirme que a sua TV box lê o formato do disco. Várias leem exFAT e não leem NTFS. Mudar o formato apaga o HD: só depois de copiar tudo.
4. Peça ao Claude: "organiza o HD J: para o LPLIX". Ele mostra o plano e espera o seu ok antes de mover pastas e de baixar legendas.

## 7. Ver na TV
O HD pronto é lido pelo app LPLIX, que cada pessoa monta a partir do código: https://github.com/lpmenezesadv-hash/lplix
