# Sonda: instruções do projeto

## Contexto
Sonda é a ferramenta do canal "Gabinete do Indizível" (@gabinetedoindizivel, horror cósmico e universo de H.P. Lovecraft, em português do Brasil). Ela sonda o canal e o nicho para ajudar a escolher o formato e o tema do próximo vídeo. Primeira versão do futuro app genérico para qualquer nicho (antes chamado Faro; Garimpo era a alternativa): ferramenta e app são o mesmo produto em fases diferentes.

Este repositório fica em `Gabinete do Indizível\09. Ferramentas\sonda`. A pasta-mãe tem o projeto do canal (decisões, pendências, roteiros); a fonte de verdade de lá é `..\..\decisoes_projeto.txt` (seção 16) e `..\..\pendencias_projeto.txt` (item 15). Não editar arquivos fora deste repositório sem me perguntar.

## Ler no começo de toda sessão
- `docs/REQUISITOS.md`: requisitos v0.1 (o que foi DECIDIDO, o que é PADRÃO e o que está a CONFERIR).
- `README.md`: estrutura e estado atual.

## Resumo do escopo
- **Meu canal:** YouTube Analytics API com login OAuth (retenção, CTR, fontes de tráfego por vídeo). O app OAuth em modo Testing derruba o refresh token em 7 dias (fonte de fórum, conferir); tratar token expirado com mensagem clara.
- **Outliers do nicho:** busca por palavras-chave em português e inglês gera canais candidatos; eu aprovo quais entram na lista de acompanhamento; outlier = views ÷ mediana do canal, com limiares ajustáveis.
- Saídas em .md e .csv (enviadas ao Claude para decidirmos juntos). Fase 1: linha de comando. Fase 2: front end com botões.

## Regras
- Orçamento ZERO: só ferramentas e APIs gratuitas. Nunca recomendar planos pagos.
- Windows, PowerShell (não bash), Python 3.14, PC com 8 GB de RAM.
- Segredos (chave da Data API, client OAuth, tokens) ficam em `config/segredos/`, fora do Git; nunca imprimir nem commitar. Dados do meu canal ficam só no PC.
- Cotas, métricas e termos da API do YouTube mudam: conferir na documentação oficial antes de afirmar e avisar quando o dado vier de fonte secundária. Posso pedir conferência na web sem avisar a cada vez.
- A busca por palavras-chave gasta muita cota: mostrar a estimativa antes de rodar e parar antes de estourar.
- Não refazer decisões já registradas; se achar que alguma deve mudar, diga por quê e peça confirmação.
- TDD sempre: escrever o teste primeiro, rodar e mostrar a falha, escrever o código mínimo para passar, depois refatorar com os testes verdes. Nada de código de produção sem um teste falhando antes.
- Arquitetura em camadas, Clean Code e SOLID só onde compensa (`docs/REQUISITOS.md`, seção 10).
- Nunca fazer commit nem push: quem faz sou eu. Ao fim de cada etapa, só sugerir a mensagem de commit. Sem remoto por ora.
- Perguntar no máximo uma coisa por vez.
- **Pensar na tela do app.** O app é o produto final. Ao sugerir uma funcionalidade nova ou uma mudança numa existente, sempre dizer como ela ficaria na tela (o que o usuário vê, o botão, a mensagem, o estado de erro) e desenhar o comando da Fase 1 para ser reaproveitado pela Fase 2. O usuário nunca deve precisar rodar script solto, editar arquivo nem colar saída: isso é problema da ferramenta, não dele.

## Estilo de resposta
Português do Brasil, tom caloroso e direto, respostas curtas, passos numerados, sem repetir o contexto. Comandos em PowerShell, cada um em seu bloco.

## Ao fim de cada sessão
Atualizar `docs/REQUISITOS.md` se algo mudou e me dizer o que registrar em `pendencias_projeto.txt` (item 15) da pasta-mãe, ou, se eu autorizar, atualizar direto (com cópia datada em `..\..\backup\`, sem sobrescrever backups existentes: conferir `ls` antes).
