# Sonda

Ferramenta do Gabinete do Indizível que sonda o canal e o nicho: mostra como cada vídeo do canal está indo e acha vídeos *outliers* (muito acima da média do próprio canal) em português e inglês, para ajudar a escolher o formato do próximo vídeo. Primeira versão do futuro app genérico para qualquer nicho (antes chamado Faro).

Estado: **requisitos v0.1 e arquitetura definidos, sem código ainda.** Ver `docs/REQUISITOS.md`.

## Módulos
- **Meu canal:** YouTube Analytics API com login OAuth.
- **Outliers do nicho:** busca por palavras-chave gera candidatos; os aprovados entram na lista de acompanhamento.

## Estrutura
- `docs/`: requisitos e decisões da ferramenta.
- `src/sonda/`: código Python em camadas (apresentação, aplicação, infraestrutura, com o domínio transversal). Ver `docs/REQUISITOS.md`, seção 10.
- `config/`: configuração de exemplo (palavras-chave, limiares). Segredos ficam em `config/segredos/`, fora do Git.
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
   poetry run sonda --help
   ```
