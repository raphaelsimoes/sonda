# Sonda

Ferramenta do Gabinete do Indizível que sonda o canal e o nicho: mostra como cada vídeo do canal está indo e acha vídeos *outliers* (muito acima da média do próprio canal) em português e inglês, para ajudar a escolher o formato do próximo vídeo. Primeira versão do futuro app genérico para qualquer nicho (antes chamado Faro).

Estado (29/11/2026): **`outliers` e `lista` funcionam com dados reais da Data API**; `palavras`, `candidatos` e `descobrir` estão prontos e testados com fontes falsas, o `descobrir` já fez uma busca real (29/11/2026), e o Console confirmou o custo de 1 unidade por busca; `relatorio` (de outliers, em `.md` e `.csv`) e `palavras sugerir` (bola de neve) estão prontos e testados com fontes falsas; `canal` ainda não. 343 testes, desenvolvidos por TDD. Ver `docs/REQUISITOS.md`.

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

O `outliers` sem `--canal` lê a lista de acompanhamento (guardada em `dados/sonda.db`, SQLite, fora do Git; o usuário não abre o arquivo, só usa o comando `lista`); com `--canal UC...` (pode repetir), lê só os canais indicados. A chave da Data API fica em `config/segredos/chave_data_api.txt` (fora do Git).
