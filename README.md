# Sonda

Ferramenta do Gabinete do Indizível que sonda o canal e o nicho: mostra como cada vídeo do canal está indo e acha vídeos *outliers* (muito acima da média do próprio canal) em português e inglês, para ajudar a escolher o formato do próximo vídeo. Primeira versão do futuro app genérico para qualquer nicho (antes chamado Faro).

Estado (06/12/2026): **Fase 1 (linha de comando) fechada.** Funcionam com dados reais: `outliers`, `lista`, `descobrir`, `candidatos`, `palavras`, `relatorio` (de outliers) e todo o módulo `canal` (alcance e CTR, funil, retenção, fontes de tráfego, `atualizar`, `tentar-de-novo` e `relatorio` do canal), além de `configurar` (estado, login e o limite de "poucos dados"). 1186 testes, desenvolvidos por TDD. A Fase 2 (app com botões) começou: `poetry run python -m sonda app` abre a janela "Meu canal" (filtro Todos, Longos e Shorts; botão **Atualizar** com confirmação do custo, andamento e resumo; **Tentar de novo** e **Entrar de novo** aparecem quando fazem sentido; **Gerar relatório** grava o `.md` e o `.csv` e abre a pasta; clicar numa linha abre o **detalhe do vídeo** (números, retenção e fontes de tráfego, sem gastar cota); a aba **Nicho** mostra a lista de acompanhamento e, com **Ver outliers** (confirma o custo antes), os outliers dos canais dela (a última leitura fica guardada no banco: o Nicho abre já com ela, com a data, e avisa se a lista mudou depois), com filtro e **Gerar relatório de outliers**, e deixa **adicionar e remover canais** da lista; a aba **Candidatos** mostra a fila da descoberta para **aprovar**, **adiar** ou **rejeitar** (sem gastar cota); a aba **Palavras-chave** cadastra e remove as palavras da descoberta e sugere novas a partir dos outliers ou do tema do seu canal (títulos dos seus vídeos e uma descrição sua); a aba **Descobrir** mostra o plano de cota de busca (quanto vai gastar e quanto resta hoje) e só busca depois de confirmar, bloqueando o que não cabe; uma faixa no topo de todas as telas avisa quando o login deve vencer (2 dias ou menos; estimativa pela data do login, com botão **Entrar de novo**); a aba **Ajustes** faz o **backup do banco** (`dados/backups/`, também por `configurar backup`) e muda o limite de "poucos dados" do CTR (salvar ou voltar ao padrão, e a tabela se refaz); a aba **Configuração** guia chave, client, login e a ativação de impressões e CTR, tudo por botão). Ver `docs/REQUISITOS.md`.

## Módulos
- **Meu canal:** YouTube Analytics API com login OAuth.
- **Outliers do nicho:** busca por palavras-chave gera candidatos; os aprovados entram na lista de acompanhamento.

## Estrutura
- `docs/`: requisitos e decisões da ferramenta.
- `src/sonda/`: código Python em camadas (apresentação, aplicação, infraestrutura, com o domínio transversal). Ver `docs/REQUISITOS.md`, seção 10.
- `config/`: valores de fábrica (limiares). As palavras-chave e a lista de acompanhamento ficam no banco e são geridas pelos comandos `palavras` e `lista`. Segredos ficam em `config/segredos/`, fora do Git.
- `tests/`: testes.

## Requisitos de ambiente
Windows, Python 3.14, Poetry, PowerShell. Credenciais geradas por mim no Google Cloud (chave da Data API e client OAuth).

## Configurar o ambiente (PowerShell, na pasta do projeto)
Pré-requisitos: Python 3.14 e Poetry instalados e no PATH (`python --version` e `poetry --version`). Se `python` abrir a Microsoft Store, desligar os aliases `python.exe` e `python3.exe` em Configurações > Aplicativos > Configurações avançadas de aplicativos > Aliases de execução do aplicativo.

1. Criar o ambiente dentro do projeto (`.venv`, ignorado pelo Git):
   ```powershell
   poetry config virtualenvs.in-project true
   ```
2. Apontar para o Python 3.14:
   ```powershell
   poetry env use C:\Users\rsimo\AppData\Local\Programs\Python\Python314\python.exe
   ```
3. Só na primeira vez (cria o `poetry.lock`):
   ```powershell
   poetry add google-api-python-client google-auth-oauthlib
   ```
   ```powershell
   poetry add --group dev pytest
   ```
   Depois, instalar o próprio projeto no `.venv` (o `poetry add` não faz isso; sem este passo, o pytest dá `No module named 'sonda'`):
   ```powershell
   poetry install
   ```
4. Nas próximas vezes, ou em outro PC, basta instalar pelo `poetry.lock`:
   ```powershell
   poetry install
   ```
5. Conferir:
   ```powershell
   poetry run pytest
   ```
   ```powershell
   poetry run python -m sonda --help
   ```

## Como rodar
Sempre com `poetry run python -m sonda <comando>`. O atalho `poetry run sonda` quebra com "O sistema não pode encontrar o caminho especificado" quando o terminal não está na página de código UTF-8 (65001), por causa do "í" de "Indizível" no caminho do projeto.

```powershell
poetry run python -m sonda lista adicionar UCxxxxxxxxxxxxxxxxxxxxxx
```
```powershell
poetry run python -m sonda lista
```
```powershell
poetry run python -m sonda outliers
```
Descobrir canais candidatos (cada busca gasta a cota própria da `search.list`: 100 por dia; o comando mostra a estimativa e pergunta antes). Cadastre as palavras, teste com **uma busca só** e, se estiver tudo certo, rode a varredura completa:

```powershell
poetry run python -m sonda palavras adicionar "lovecraft" --idioma pt
```
```powershell
poetry run python -m sonda descobrir --palavra lovecraft --ultimos-meses 3
```
```powershell
poetry run python -m sonda descobrir
```
```powershell
poetry run python -m sonda candidatos
```
```powershell
poetry run python -m sonda candidatos aprovar UCxxxxxxxxxxxxxxxxxxxxxx UCyyyyyyyyyyyyyyyyyyyyyy
```
`aprovar`, `rejeitar` e `adiar` aceitam um ou vários IDs na mesma linha, e cada um faz uma coisa diferente:

- **aprovar**: o canal entra na lista de acompanhamento;
- **rejeitar**: descarta o canal **para sempre** (ele nunca mais volta como candidato);
- **adiar**: deixa para **decidir depois** (o canal continua na fila de candidatos).

`rejeitar` e `adiar` também tiram da lista um canal que você tenha aprovado por engano. `lista adicionar` e `lista remover` também aceitam vários IDs de uma vez.
Depois da primeira busca real, confira no Google Cloud Console (APIs e serviços, YouTube Data API v3, cotas) se "Search Queries per day" subiu 1.

Achar palavras novas para a busca (bola de neve): o comando lê os títulos dos outliers da lista, mostra as palavras que mais se repetem e pergunta quais cadastrar (digite os números; Enter = nenhuma):

```powershell
poetry run python -m sonda palavras sugerir
```

Gerar o relatório de outliers (um `.md` para ler e um `.csv` para o Excel, com data e hora no nome, na pasta `relatorios/`, fora do Git; nunca sobrescreve um relatório anterior). Sem `--canal`, usa a lista de acompanhamento:

```powershell
poetry run python -m sonda relatorio
```

### Meu canal (Analytics API)
Antes de tudo, veja o que já está pronto (chave, client OAuth e login; não mostra nenhum segredo):

```powershell
poetry run python -m sonda configurar
```
```powershell
poetry run python -m sonda configurar login
```
O login vale 7 dias (app em modo de teste do Google); quando vencer, o app avisa e basta repetir `configurar login`.

Rotina de sempre: atualizar tudo de uma vez (alcance só dos dias novos, desempenho e, para os 10 vídeos mais vistos, retenção e fontes de tráfego) e gerar o relatório para levar ao Claude do canal:

```powershell
poetry run python -m sonda canal atualizar
```
```powershell
poetry run python -m sonda canal relatorio
```
Se alguma coisa falhar na atualização, tente de novo só o que faltou (não baixa nada que já está guardado):

```powershell
poetry run python -m sonda canal tentar-de-novo
```
Para ler o que já está guardado, sem gastar cota da Analytics API: `canal ver-funil`, `canal ver-retencao`, `canal ver-fontes` e `canal ver-alcance` (todos aceitam `--dias N`; os dois do meio aceitam `--video ID`). O funil mostra o tipo de cada vídeo (Longo ou Short): não compare a retenção de um com a do outro. Os comandos `canal ativar-ctr`, `ver-ctr`, `baixar-ctr`, `baixar-desempenho`, `baixar-retencao` e `baixar-fontes` fazem cada etapa isolada.

A partir de quantas impressões o CTR deixa de levar o aviso de "poucos dados" (padrão de fábrica: 100):

```powershell
poetry run python -m sonda configurar poucos-dados
```
```powershell
poetry run python -m sonda configurar poucos-dados 250
```
```powershell
poetry run python -m sonda configurar poucos-dados --padrao
```

Backup do banco (copia só `dados/sonda.db` para `dados/backups/`, sem sobrescrever nem apagar nada):

```powershell
poetry run python -m sonda configurar backup
```

O `outliers` sem `--canal` lê a lista de acompanhamento (guardada em `dados/sonda.db`, SQLite, fora do Git; o usuário não abre o arquivo, só usa o comando `lista`); com `--canal UC...` (pode repetir), lê só os canais indicados. A chave da Data API fica em `config/segredos/chave_data_api.txt` (fora do Git).
