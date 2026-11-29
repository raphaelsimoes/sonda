# Sonda: requisitos (rascunho v0.1)

Criado em 27/11/2026. Origem: pendências, item 15; decisões, seção 16. Nome do produto: **Sonda** (escolhido por mim em 27/11/2026; substitui Faro e Garimpo, que estavam reservados ao app genérico: é o mesmo produto em fases diferentes).

Atualizado em 29/11/2026 (regra "nada de arquivo manual": estado e configuração pelo app, seção 7; ideias de descoberta reordenadas, seção 11; nova seção 12, primeira configuração guiada). Antes: 28/11/2026 (stack, interface, arquitetura, vizinhos no tempo, lista de acompanhamento).

Legenda: **[DECIDIDO]** definido por mim em chat | **[PADRÃO]** sugestão do Claude, ajustável | **[CONFERIR]** depende de checagem na documentação oficial.

## 1. Objetivo
Ajudar a escolher o formato e o tema do próximo vídeo com dados: (a) ver como cada vídeo do meu canal está indo; (b) achar vídeos *outliers* do nicho (muito acima da média do próprio canal), em português e inglês.
Pronto quando: primeiro relatório gerado e usado na escolha de formato (pendências, item 15).

## 2. Restrições
- Orçamento zero: só ferramentas e APIs gratuitas. Python no Windows (PowerShell), PC de 8 GB. [DECIDIDO]
- Python 3.14 (migrado do 3.12 em 28/11/2026). Gerenciador de pacotes: Poetry. [DECIDIDO em 28/11/2026]
- Dependências de execução: `google-api-python-client`, `google-auth-oauthlib` e `tzdata` (este, adicionado em 29/11/2026, é só dados de fuso horário: o Python no Windows não traz o banco de fusos, e a cota zera no horário do Pacífico). [DECIDIDO em 29/11/2026]
- Sem Electron: pesado para 8 GB e exigiria uma segunda linguagem; a interface fica em Python. [DECIDIDO em 28/11/2026]
- Credenciais (chave da Data API, client OAuth) geradas por mim, fora do repositório, nunca versionadas. [PADRÃO]
- Dados do meu canal ficam só no PC. [PADRÃO]
- Uso dentro dos termos da API do YouTube; regras e cotas mudam, conferir na fonte oficial. [CONFERIR]

## 3. Módulo A: Meu canal
- Fonte: YouTube Analytics API com login OAuth (conta do canal). [DECIDIDO]
- Por vídeo: views, tempo de exibição, retenção média e curva de retenção (primeiros 60 s e até 1:30), impressões e CTR da miniatura, inscritos ganhos, fontes de tráfego. [CONFERIR nomes e disponibilidade das métricas na Analytics API; Shorts à parte]
- Janelas de comparação: 24 h, 7 dias, 28 dias e vida toda. [PADRÃO]
- Comparar com as metas do item 14 (views médias > ~1.500, retenção média > 40%) e com a média do próprio canal. [PADRÃO]
- Distinguir vídeo longo de Short pelo tipo oficial da Analytics API (dimensão `creatorContentType`, valor `SHORTS`; conferido na documentação em 28/11/2026). [PADRÃO]
- Login: o app OAuth em modo Testing derruba o refresh token a cada 7 dias (fonte de fórum). A ferramenta deve detectar token expirado e explicar como refazer o login, sem travar. [CONFERIR]

## 4. Módulo B: Outliers do nicho
- Fluxo em duas etapas: [DECIDIDO]
  1. **Descoberta por palavras-chave** (o canal ainda não tem lista): busca por termos configuráveis gera uma lista de **canais candidatos**.
  2. **Lista de acompanhamento (watchlist):** eu aprovo, canal a canal, quais candidatos entram (ou não). Só os da lista são lidos a fundo.
  - Implementada em 28/11/2026: `lista`, `lista adicionar UC...` (valida o canal na Data API, 1 unidade) e `lista remover UC...`; canal repetido não gasta cota. Enquanto o `descobrir` não existe, os canais entram à mão. Desde 29/11/2026 fica no SQLite (`dados/sonda.db`), atrás da mesma porta; o JSON antigo foi abandonado (o arquivo nem existia no disco, então não houve dados a migrar). [PADRÃO]
  - O `descobrir` nunca lê o histórico inteiro de um canal: só triagem (seção 11). A leitura completa, pela playlist de uploads (~9 unidades para 200 vídeos), é só para quem entrou na lista. A busca (`search.list`) é a única chamada cara e só existe na descoberta. [PADRÃO]
- Idiomas: português e inglês, com palavras-chave por idioma e relatórios que permitem separar ou juntar os dois. [DECIDIDO]
- Dados por vídeo: título, data, duração, views, likes, comentários, canal, inscritos do canal, tipo (longo ou Short). [PADRÃO]
- Tipo (longo ou Short) nos canais do nicho: a Data API não informa o tipo nem a proporção da tela, então o domínio marca "provável Short" pela duração e data: até 14/10/2024, <= 60 s; a partir de 15/10/2024, <= 180 s (regra oficial: Shorts de até 3 min, verticais ou quadrados, desde 15/10/2024). Risco aceito: vídeo horizontal curto marcado como Short. [PADRÃO, aprovado em 28/11/2026]
- Nunca misturar Short e longo na mesma mediana: desde 31/03/2025, as views de Shorts contam cada reprodução e repetição, sem tempo mínimo (Data API, Revision History). [PADRÃO]
- Outlier = views ÷ mediana de views dos **vizinhos no tempo**: os 20 vídeos do mesmo tipo publicados mais perto dele (excluindo o próprio), com idade mínima do vídeo e tamanho mínimo do canal; limiares ajustáveis. Valores iniciais: razão >= 3, vídeo com >= 14 dias, canal com >= 10 vídeos maduros do tipo, 20 vizinhos. Vídeos mais novos que a idade mínima ficam fora da base. Motivo: com a mediana do canal inteiro, o primeiro teste real (28/11/2026) mostrou vídeos antigos e de fases fortes do canal como falsos outliers. [PADRÃO, vizinhos aprovados em 28/11/2026]
- Classificação do formato (ranking, mistério, lore, adaptação etc.): primeiro manual ou por regras simples a partir do título; análise assistida pelo Claude a partir do relatório. [PADRÃO]
- Cota: a busca por palavras-chave é cara em cota; mostrar a estimativa de gasto antes de rodar, registrar o consumo do dia e parar antes de estourar. Preferir listar uploads do canal (barato) à busca.
  - Conferido na documentação oficial em 28/11/2026: `channels.list`, `playlistItems.list` e `videos.list` custam 1 unidade cada (até 50 itens por chamada); cota padrão de 10.000 unidades/dia. Ler um canal de 200 vídeos custa ~9 unidades.
  - `search.list`: tem cota própria, separada da geral. **Conferido no Google Cloud Console em 29/11/2026** (projeto Sonda, API de serviço, cotas): "Search Queries per day" = **100** e "Search Queries per minute" = **100** (ajustáveis: Sim); "Queries per day" geral = 10.000, "Queries per minute" = 1.800.000; uso atual 0. A documentação oficial recente fala em 1 unidade por chamada nesse balde, e cada página extra de resultados conta como nova busca; versões antigas da tabela ainda dizem 100 unidades (valor de 2014). O **custo por chamada** ainda não foi visto no Console: **confirmar na primeira busca real** (o "Uso atual" de "Search Queries per day" deve subir 1). A cota zera à meia-noite do horário do Pacífico (cerca de 5h em Brasília). [PADRÃO: limite de 100 buscas/dia; CONFERIR o custo na 1ª busca]
  - O `sonda.toml` ([cota]) guarda `limite_buscas_dia = 100` (balde da `search.list`), `limite_diario = 10000` (cota geral, ainda não usada pelo código) e `margem_seguranca = 0.10`; o teto de buscas por dia é o limite menos a margem (90). [PADRÃO]
  - Transmissões ao vivo e agendadas (`liveBroadcastContent` diferente de `none`) ficam fora da coleta. [PADRÃO]
- Cache local para não repetir chamadas já feitas. [PADRÃO]

## 5. Saídas
- Relatório .md (legível) e .csv (dados), com data no nome, para eu enviar ao Claude e decidirmos juntos. [DECIDIDO]
- Relatório do canal e relatório de outliers separados; o de outliers traz link, título, razão do outlier, canal, idioma e formato. [PADRÃO]
- Histórico: guardar cada coleta para ver a evolução dos vídeos do canal ao longo dos dias. [PADRÃO]

## 6. Interface
- Fase 1: linha de comando (PowerShell) com subcomandos, por exemplo `configurar`, `canal`, `descobrir`, `lista`, `palavras`, `outliers`, `relatorio`. [PADRÃO]
- Princípio: tudo o que o usuário faz na CLI tem de caber depois em um botão. Nenhuma tarefa exige editar arquivo à mão. [DECIDIDO em 29/11/2026]
- Rodar sempre com `poetry run python -m sonda <comando>`: o atalho `poetry run sonda` quebra com o "í" de "Indizível" no caminho quando o terminal não está em UTF-8 (página 65001).
- Estado em 29/11/2026: `outliers` (com `--canal` ou pela lista) e `lista` funcionam com dados reais; `palavras`, `candidatos` e `descobrir` estão prontos e testados com fontes falsas, **mas o `descobrir` ainda não rodou uma busca real** (a primeira confirma o custo por chamada no Console); `canal` e `relatorio` ainda não.
- Fase 2: front end com botões, uso sem terminal, só no PC. Acesso pelo celular descartado: para o canal no celular, usar o app YouTube Studio. [DECIDIDO em 28/11/2026]
- Tecnologia da fase 2: app de janela em Python; NiceGUI em modo nativo (WebView2) sugerido, alternativas Flet ou PySide6. [PADRÃO]
- A lógica fica em `src/sonda/`; a CLI e o front end só chamam essas funções. [PADRÃO]

## 7. Armazenamento
- **Nada de arquivo editado à mão.** O público final inclui criadores que não programam. Tudo o que o usuário decide fica no SQLite (um arquivo) e é gerido por comandos agora e por botões na fase 2: lista de acompanhamento, candidatos e decisões (aprovado, rejeitado, adiado), palavras-chave por idioma e limiares. [DECIDIDO em 29/11/2026]
- Valores padrão de fábrica (limiares iniciais, palavras-chave de exemplo) ficam em arquivo no código; o usuário os altera pelo app, nunca no arquivo. [PADRÃO]
- A lista de acompanhamento passou do JSON para o SQLite em 29/11/2026 (`dados/sonda.db`, tabela `lista_acompanhamento`, em `infraestrutura/lista_sqlite.py`). Os casos de uso dependem de uma porta (`Protocol`), então só a infraestrutura mudou. Exportar a lista em JSON, para backup, continua opcional e fica para depois. [PADRÃO, 29/11/2026]
- Segredos: arquivo em `config/segredos/`, fora do Git (`.gitignore`), **criado e gravado pelo próprio app** na primeira configuração (seção 12); o usuário nunca o abre. Para o meu uso e a validação, o arquivo basta. Ao abrir para outros criadores, avaliar solução mais robusta (por exemplo o Gerenciador de Credenciais do Windows via `keyring`, a conferir no Python 3.14). [DECIDIDO em 29/11/2026]

## 8. Fora do escopo (por ora)
- Raspagem (scraping) de páginas do YouTube.
- Análise de comentários, transcrição de concorrentes e qualquer coisa que exija plano pago.
- Abrir para outros criadores: só se o produto for validado (decisões, seção 16).

## 9. Critério de validação (do produto)
A ferramenta ajudou a escolher os formatos dos primeiros vídeos e eles foram melhores do que seriam sem ela (por exemplo, acima da média do canal).

## 10. Arquitetura [DECIDIDO em 28/11/2026]
- Camadas, cada uma só fala com a de baixo: **apresentação** (`cli`; `gui` na fase 2) -> **aplicação** (casos de uso; sem HTTP nem SQL) -> **infraestrutura** (APIs do YouTube, OAuth, cota, SQLite, config TOML, escrita de .md/.csv).
- Exceção única: o **domínio** (modelos como Video, Canal, Metricas e regras puras: razão de outlier, Short ou longo, formato pelo título) é transversal. Todas as camadas podem importá-lo; ele não importa nenhuma.
- Clean Code em todo o projeto. SOLID só onde compensa: DIP nas bordas da infraestrutura (casos de uso dependem de `typing.Protocol` em `aplicacao/portas.py`, e os testes usam versões falsas, sem rede nem cota); SRP com um caso de uso por arquivo e a cota separada do cliente da API. No resto, funções e dataclasses simples.
- Montagem das dependências num único ponto: `composicao.py`, reaproveitado pela GUI na fase 2.
- Nomes do código em português.
- Desenvolvimento por TDD: escrever o teste primeiro, vê-lo falhar (código inexistente), escrever o código mínimo para passar e depois refatorar (vermelho, verde, refatorar). [DECIDIDO em 28/11/2026]
- Estrutura:
```text
src/sonda/
  apresentacao/   cli.py (gui/ na fase 2)
  aplicacao/      coletar_canal, descobrir_candidatos, gerenciar_lista,
                  calcular_outliers, gerar_relatorio, portas (Protocols)
  dominio/        modelos, outliers, formato
  infraestrutura/ youtube/ (data_api, analytics_api, autenticacao, cota),
                  banco/ (sqlite, repositorios), config, relatorios/ (markdown, csv)
  composicao.py
tests/            espelha src/; domínio e aplicação testados sem rede
```

## 11. Descoberta de candidatos: ideias por ordem de implementação (revista em 29/11/2026)
Contexto: o teste inicial (busca manual por "Lovecraft" no YouTube, 2 canais escolhidos à mão) serve como semente, mas tem dois limites: a busca ordena por relevância (favorece canais grandes) e 2 canais não formam amostra. As ideias abaixo automatizam o `descobrir` e tornam a escolha menos enviesada. Ordem revista em 29/11/2026 (a antiga ideia 4 virou regra na seção 4; as antigas 3 e 6 subiram). Precede tudo: migrar a lista de acompanhamento para o SQLite (seção 7). [PADRÃO; aprovar ao recomeçar]

1. **Pré-filtro views ÷ inscritos (ranking dos candidatos).** Para cada vídeo achado na busca, calcular views ÷ inscritos do canal (`videos.list` e `channels.list`, 1 unidade por até 50 itens) e ordenar os candidatos por essa razão. É só triagem: o outlier de verdade continua sendo o cálculo por vizinhos no tempo (seção 4). Cuidados: aplicar a idade mínima de 14 dias (vídeo antigo acumula views); marcar provável Short pela duração e ranquear à parte; ignorar ou marcar à parte canais com inscritos ocultos ou zero; a API arredonda os inscritos, aceitável para triagem. Domínio puro, testável sem rede.
   - **Implementada em 29/11/2026 (sem a busca):** `dominio/triagem.py` (`triar`), `aplicacao/triar_candidatos.py` e, na Data API, `videos_por_ids` e `inscritos_dos_canais` (lotes de 50; inscritos ocultos ou canal não devolvido viram `None`). O ranking é **por canal**, com o melhor vídeo dele como representante (é o vídeo que disparou o filtro, para a ideia 2); longos e Shorts em listas separadas; canais sem inscritos úteis vão para `sem_inscritos`. Falta ligar ao `descobrir`, que depende da `search.list` (ideia 5 e conferência do limite no Console). [PADRÃO]
2. **Memória de candidatos e decisões (no SQLite).** Guardar, por candidato, os termos e a janela de data que o trouxeram, o vídeo que disparou o filtro e a decisão (aprovado, rejeitado, adiado). Canais da lista ou rejeitados não reaparecem, e canais repetidos não gastam cota. Rejeitar e adiar são ações do app, não de arquivo.
   - **Implementada em 29/11/2026 (sem CLI):** `dominio/candidatos.py` (`Candidato`, `Decisao`), `aplicacao/gerenciar_candidatos.py` (`registrar_triagem`, `candidatos_para_decidir`, `decidir`, `canais_conhecidos`), `infraestrutura/candidatos_sqlite.py` (tabela `candidatos` no mesmo `dados/sonda.db`; `infraestrutura/banco.py` guarda a transação compartilhada com a lista). Regras: canal da lista, aprovado ou rejeitado não reaparece; **pendente e adiado reaparecem** na fila de decisão (maior razão primeiro), juntando os termos novos sem duplicar e trocando o vídeo que disparou o filtro só se a razão for maior; **aprovar põe o canal na lista sem chamar a API** (o nome já está guardado); `triar_candidatos` aceita `canais_ignorados` para não consultar inscritos de canais conhecidos. Guardado por candidato: canal, vídeo (id, título e razão), termos e decisão. Ficam para depois: a **janela de data** (nasce com a ideia 5) e os **comandos da CLI** (`candidatos`, `aprovar`, `rejeitar`, `adiar`), que entram junto com o `descobrir`, porque antes disso não haveria candidatos para mostrar. [PADRÃO]
3. **Palavras-chave geridas pelo app.** Comando `palavras adicionar/remover/listar` (idioma pt ou en), depois um campo na tela. Termos novos podem vir da aba Pesquisa do YouTube Studio ("Pesquisa do público"): o usuário copia e cola no app. Resolve também a "lista inicial de palavras-chave" (seção 13) e é pré-requisito da ideia 4.
   - **Implementada em 29/11/2026 (CLI pronta; campo na tela fica para a fase 2):** `dominio/palavras.py` (`Palavra`, `Idioma`), `aplicacao/gerenciar_palavras.py`, `infraestrutura/palavras_sqlite.py` (tabela `palavras` em `dados/sonda.db`) e o comando `palavras` (`palavras`, `palavras --idioma en`, `palavras adicionar "termo" --idioma pt`, `palavras remover "termo" --idioma pt`; `--idioma` obrigatório ao adicionar e remover). Regras: o termo é limpo (espaços sobrando saem); a comparação ignora maiúsculas e minúsculas; o mesmo termo pode existir em pt e en; termo vazio é recusado; erros e a escolha de idioma em português. **Os campos `palavras_pt` e `palavras_en` saíram do `sonda.toml` e da `Configuracao`**, para não haver duas fontes de verdade. Sem palavras de fábrica: a lista começa vazia e quem decide os termos é o usuário. Falta o passo de colar termos da aba Pesquisa do Studio, que na fase 1 é simplesmente adicionar à mão pelo comando. [PADRÃO]
4. **Varrer vários termos e contar aparições por canal.** Rodar todas as palavras-chave (PT e EN), juntar os canais distintos e registrar em quantos **termos distintos** cada um apareceu (a janela de data não conta como aparição extra). Canal que aparece em muitos termos é do nicho de verdade; o que aparece em um só é ruído. Segundo critério de ordenação, depois da razão da ideia 1.
   - **Implementada em 29/11/2026 (sem a busca real):** `dominio/aparicoes.py` (`Achado`, `contar_aparicoes`: vários vídeos do mesmo canal no mesmo termo contam uma vez; o mesmo termo em pt e en, ou com outra caixa, também), `aplicacao/varrer_termos.py` (`varrer_termos`: uma busca por palavra, com o idioma dela, pela porta `FonteBusca`; devolve os vídeos sem repetir e os termos de cada canal). A triagem passou a carregar os **termos do canal** em cada `ItemTriagem` e **desempata por eles** (a razão continua valendo mais). Acréscimo meu, desligado por padrão: `minimo_termos` maior que 1 corta o ruído de quem apareceu em poucos termos, **antes** de consultar os inscritos (sem gastar cota). `registrar_triagem` agora usa os termos de cada item (antes recebia uma lista única). **Falta o adaptador da `search.list`** (porta `FonteBusca`), que espera a conferência do limite no Console e as janelas de data da ideia 5; a estimativa de cota (palavras × buscas) também vai no `descobrir`. [PADRÃO]
5. **Fatiar a busca por janelas de data** (`publishedAfter` e `publishedBefore`, por exemplo por trimestre) em vez de uma busca única, porque cada janela mostra canais diferentes e canais pequenos aparecem. Não usar `order=viewCount` (traz os gigantes); preferir relevância dentro de cada janela. Mostrar antes de rodar quantas buscas a combinação termos × janelas vai gastar e parar antes de estourar o limite diário (seção 4). [Limite conferido em 29/11/2026: 100 buscas por dia, seção 4; com 100 por dia, 10 palavras × 4 janelas já gastam 40% do dia]
   - **Implementada em 29/11/2026 (sem a busca real):** decidido por mim que **quem roda informa o período e o tamanho da janela**, com **trimestre (3 meses) como padrão** do tamanho; **período padrão: os últimos 24 meses, em trimestres** (8 janelas por palavra; com 5 palavras são 40 buscas, 40% do dia), decidido por mim em 29/11/2026 e ajustável por quem roda. `dominio/janelas.py` (`Janela`, `gerar_janelas(inicio, fim, meses=3)`: janelas contíguas, início vale e fim não, última cortada no fim do período, dia do mês ajustado ao mês de chegada); `aplicacao/planejar_busca.py` (`planejar_busca`: palavras × janelas, ou uma busca por palavra sem janelas; `CotaDeBuscaInsuficiente`); `varrer_termos` aceita `janelas` e `buscas_disponiveis`, busca palavra por palavra em cada janela, **recusa antes da primeira busca** se a conta passar do saldo (tudo ou nada) e devolve `buscas_feitas`. A porta `FonteBusca.buscar` ganhou o parâmetro `janela`. A janela não conta como aparição extra (ideia 4). Só a primeira página de resultados de cada consulta é lida (cada página extra seria nova busca). **Ficam para o `descobrir`:** o adaptador da `search.list` (`publishedAfter` e `publishedBefore`, `relevanceLanguage`, sem `order=viewCount`), mostrar a estimativa antes de rodar. [PADRÃO]
   - **Adaptador da `search.list` implementado em 29/11/2026 (`descobrir`, fatia 2; ainda sem busca real):** `infraestrutura/youtube/busca_api.py` (`FonteBuscaDataApi`, porta `FonteBusca`): `part=snippet`, `type=video`, `maxResults=50`, `q` = o termo, `relevanceLanguage` = `pt` ou `en` (**dá preferência ao idioma, sem excluir os outros**, para não cortar canais bilíngues; decidido por mim em 29/11/2026), `publishedAfter` e `publishedBefore` em RFC 3339 UTC quando há janela, **sem `order`** (nada de `viewCount`) e **só a primeira página** (página extra seria nova busca). Cada resultado vira `Achado(video_id, canal_id)`; resultado sem `videoId` é ignorado. Montada em `composicao.fonte_de_busca()` já embrulhada no `FonteBuscaContada`, então cada chamada entra no consumo do dia. A busca devolve vídeos de qualquer duração e transmissões ao vivo: a triagem as trata depois, pelo `videos.list`. A fatia 3 (comandos `descobrir` e `candidatos`) está descrita no item seguinte.
   - **Comandos `descobrir` e `candidatos` implementados em 29/11/2026 (fatia 3; testados só com fontes falsas):** `aplicacao/descobrir_candidatos.py` junta varredura, triagem e memória: varre as palavras nas janelas, tria pela razão views ÷ inscritos, deixa de fora os canais da lista e os já aprovados ou rejeitados **antes** de consultar inscritos, e guarda os canais (achados por vídeos longos e por Shorts) como candidatos pendentes. `descobrir [--ultimos-meses 24] [--janela-meses 3] [--idioma pt|en] [--palavra TERMO] [--minimo-termos 1] [--sim]`: monta as janelas dos últimos N meses, calcula o saldo do dia (limite − margem − usadas hoje), **mostra a estimativa antes de rodar** ("Vai gastar N buscas. Hoje restam M..."), **recusa sem perguntar** se não couber, pergunta `Continuar? [s/N]` (só `s` ou `sim` seguem; qualquer outra resposta, ou entrada fechada, cancela sem buscar; `--sim` pula a pergunta) e, ao fim, mostra os candidatos por razão, os canais sem inscritos visíveis e como decidir. `--palavra` e `--idioma` restringem as palavras (uma palavra por 1 janela = 1 busca, bom para o primeiro teste). `candidatos` mostra a fila (pendentes e adiados, maior razão primeiro, com título, link, termos e a marca de adiado) e `candidatos aprovar|rejeitar|adiar UC...` registra a decisão; aprovar põe o canal na lista sem chamar a API. `composicao` ganhou `agora()`, `fonte_de_busca()` e `fonte_de_candidatos()`. **Limite conhecido:** se a varredura falhar no meio (rede, cota), as buscas já feitas ficam contadas no consumo do dia, mas os resultados parciais **não são guardados** (a varredura é tudo ou nada); então vale começar por testes pequenos. Padrões deste comando: período de 24 meses e janela de 3, na própria CLI (`ULTIMOS_MESES_PADRAO` e `JANELA_MESES_PADRAO`), e não no `sonda.toml`. [PADRÃO]
   - **Consumo diário implementado em 29/11/2026:** `dominio/dia_da_cota.py` (`dia_da_cota`: o dia é o do horário do Pacífico, com horário de verão; instante sem fuso é recusado), `aplicacao/controlar_cota_busca.py` (`buscas_disponiveis`: limite menos a margem menos o já usado hoje, nunca negativo; `FonteBuscaContada`, decorador de `FonteBusca` que registra 1 busca por chamada e **conta também a chamada que falha**, porque ela gasta cota), porta `RegistroConsumo` e `infraestrutura/consumo_sqlite.py` (tabela `consumo_busca`, uma linha por dia, soma por UPSERT, no mesmo `dados/sonda.db`). O `sonda.toml` ganhou `limite_buscas_dia`, lido com validação (limite positivo, margem de 0 até menos de 1). A trava da `varrer_termos` agora pode usar o saldo real entre execuções. **Limite:** o registro conta só as buscas feitas pela Sonda; buscas feitas por outro programa no mesmo projeto Google não entram, então o Console continua sendo a verdade. [PADRÃO]
6. **Bola de neve a partir dos outliers.** Depois de achar outliers na lista, sugerir como termos novos as palavras mais repetidas nos títulos deles (por exemplo, "ranking", "explicado", "verdadeira história"), com um botão ou comando para aceitá-las (ideia 3). Depende de `outliers` e da classificação de formato (seção 4), então vem por último.

Lacunas a tratar (apontadas em 29/11/2026, sem ordem ainda):
- **Ruído do nicho.** A busca por "Lovecraft" traz jogos, RPG, música e reação. Considerar `relevanceLanguage` na busca e uma lista de termos excludentes, também gerida pelo app.
- **Critério de parada.** Definir quantos candidatos bastam ou quando uma rodada de descoberta termina.
- **Idioma.** A Data API não dá o idioma com confiança; usar `relevanceLanguage` por busca e registrar o idioma pelo termo que trouxe o candidato.

## 12. Instalação e primeira configuração [DECIDIDO em 29/11/2026]
Princípio: um criador que não programa precisa chegar ao primeiro relatório sem abrir arquivo, sem renomear nem mover nada. Comando `configurar` na fase 1; primeira tela do app na fase 2.
1. **Chave da Data API.** O app mostra o passo a passo para criá-la no Google Cloud Console; o usuário só cola a chave. O app a valida com uma chamada de 1 unidade e a grava sozinho em `config/segredos/`. Chave inválida: mensagem que diz o que fazer.
2. **Login do canal (OAuth).** O usuário baixa o arquivo do client no Google Cloud e o app o recebe (seletor de arquivo na GUI; caminho no comando), copia para o lugar certo e abre o navegador para o login.
3. **Token expirado.** A mensagem de erro leva direto ao "refazer login", sem instrução técnica.
4. **Estado.** `configurar` sem argumentos mostra o que está pronto e o que falta, sem imprimir segredo algum.
5. **Guia do Cloud Console.** Criar a chave e o client é a parte mais difícil para quem não programa e o maior risco de abandono; vira texto curto dentro do app, com prints depois.
6. Armazenamento dos segredos: arquivo, gravado pelo app (seção 7). Solução mais robusta fica para quando o app abrir para outros criadores.
7. **Termos iniciais sugeridos pelo tema do canal (fase 2; proposta de 29/11/2026, a decidir).** Depois do login, o app lê o que o canal diz de si (descrição, palavras-chave do canal, títulos e tags dos vídeos) e propõe uma lista de termos para o usuário marcar; **nada entra sozinho**. Sem busca: só leituras de 1 unidade (`channels.list` e `videos.list`); [CONFERIR se `brandingSettings` é legível só com a chave]. Extração **por regras, sem IA** (orçamento zero): palavras e expressões de 2 a 3 palavras mais frequentes, sem palavras vazias (pt e en); o idioma sugerido vem do `defaultLanguage` do canal ou do próprio texto. Canal novo, com poucos vídeos, dá pouco sinal: o app pergunta "Sobre o que é o seu canal?" e usa 1 a 3 frases como sementes. O outro idioma o usuário adiciona à mão (o app não traduz). O mesmo extrator serve à ideia 6 da seção 11 (bola de neve), mudando só a fonte (títulos dos outliers). Para o canal Gabinete do Indizível, a lista inicial segue manual, pelo comando `palavras`. [PADRÃO]

## 13. Em aberto
- (Nome do produto: resolvido, Sonda.)
- Lista inicial de palavras-chave em português e em inglês: o comando `palavras` já existe (ideia 3); falta eu escolher os termos.
- Guardar os segredos de forma mais robusta antes de abrir para outros criadores (seção 12).
- Texto do guia do Cloud Console (chave e client OAuth) para a primeira configuração.
- Lacunas da seção 11: ruído do nicho, critério de parada e idioma.
- Nomes e disponibilidade exatos das métricas de retenção e CTR na Analytics API.
- Tecnologia do front end (fase 2): app de janela em Python, NiceGUI sugerido, a confirmar.
- Se o repositório tem remoto (GitHub) ou fica só local.
