"""O ÚNICO lugar com estilo das telas (regra da Fase 2, de 06/12/2026).

As telas nunca escrevem classe, cor, fonte ou tamanho no próprio código: usam os nomes daqui,
escolhidos pelo papel (erro, aviso, título...), não pela aparência. Só o vocabulário padrão do
Quasar/NiceGUI entra: text-h5, text-caption, color=primary, negative, warning... O redesenho
troca este módulo, e não cada tela. `tests/apresentacao/test_estilo.py` vigia as duas pontas.

Constantes `PROP_*` vão em `.props(...)`; as demais vão em `.classes(...)`.
"""

# --- Textos ---------------------------------------------------------------------
TITULO_DO_APP = "text-h5"
TITULO_DE_SECAO = "text-h6 q-mt-md"
SUBTITULO = "text-subtitle1"
TEXTO = "text-body2"
TEXTO_COM_MARGEM = "text-body1 q-mt-md"
DISCRETO = "text-caption text-grey-7"

# --- Mensagens ------------------------------------------------------------------
ERRO = "text-body1 text-negative"
ERRO_COM_MARGEM = "text-body1 text-negative q-mt-md"
SUCESSO_COM_MARGEM = "text-body1 text-positive q-mt-md"
AVISO = "text-body2 text-warning"
AVISO_DISCRETO = "text-caption text-warning"

# --- Disposição -----------------------------------------------------------------
LARGURA_TOTAL = "w-full"
CAIXA_DE_TEXTO = "max-w-md"
CAMPO_LARGO = "w-96"
LINHA_CENTRALIZADA = "items-center"
LINHA_A_DIREITA = "justify-end w-full"

# --- Propriedades do Quasar (vão em .props) ---------------------------------------
PROP_BOTAO_SECUNDARIO = "flat"
PROP_BOTAO_DE_ALERTA = "color=negative"
PROP_ICONE_PRONTO = "color=positive"
PROP_ICONE_PENDENTE = "color=grey"
PROP_ENVIO_DE_JSON = "accept=.json flat"
PROP_DIALOGO_LARGO = "full-width"
PROP_BARRA = "rounded"

# --- Estrutura da janela (nomes de papel; as regras ficam em assets/sonda.css) ----------------
PROP_MENU_LATERAL = "width=236 bordered"
MARCA = "sonda-marca items-center"
LOGO = "sonda-logo"
MARCA_NOME = "sonda-marca-nome"
GRUPO_DO_MENU = "sonda-grupo-do-menu"
ITEM_DO_MENU = "sonda-item-do-menu"
ITEM_DO_MENU_ATIVO = "sonda-item-do-menu sonda-item-do-menu-ativo"
ICONE_DO_MENU = "sonda-icone-do-menu"
CONTADOR_DO_MENU = "sonda-contador"
ESPACO_FLEXIVEL = "sonda-espaco-flexivel"
CONTEUDO = "sonda-conteudo"

# --- Cartões, avisos, tabela e painel lateral (fatia 3 do redesenho; regras em assets/sonda.css) ---
GRADE_DE_CARTOES = "sonda-grade-de-cartoes"
CARTAO = "sonda-cartao"
CARTAO_ROTULO = "sonda-cartao-rotulo"
CARTAO_VALOR = "sonda-cartao-valor"
CARTAO_APOIO = "sonda-cartao-apoio"
NOTA_INFORMATIVA = "sonda-nota"
NOTA_DE_ALERTA = "sonda-nota sonda-nota-alerta"
FILTRO = "sonda-filtro"
TABELA = "sonda-tabela w-full"
PROP_PAINEL_LATERAL = "position=right full-height"
PAINEL_LATERAL = "sonda-painel-lateral"
PAINEL_TITULO = "sonda-painel-titulo"
GRADE_DE_NUMEROS = "sonda-grade-de-numeros"
NUMERO_ROTULO = "sonda-numero-rotulo"
NUMERO_VALOR = "sonda-numero-valor"
DESTAQUE_DA_QUEDA = "sonda-destaque-da-queda"
# Células da tabela (modelos do Quasar; as etiquetas e a barra usam classes sonda-*)
PROP_CELULA_DO_TIPO = (
    "<q-td :props=\"props\"><span :class=\"'sonda-etiqueta sonda-etiqueta-' + props.row.tipo_codigo\">"
    "{{ props.value }}</span></q-td>"
)
PROP_CELULA_DA_RETENCAO = (
    "<q-td :props=\"props\"><div class=\"sonda-retencao\"><span>{{ props.value }}</span>"
    "<div class=\"sonda-barra\"><i :style=\"{ width: props.row.retencao_valor + '%' }\"></i></div></div></q-td>"
)

# --- Nicho e Candidatos (fatia 4) ---
BARRA_DE_ACAO = "sonda-barra-de-acao items-center"
CONTAGEM_DA_SELECAO = "sonda-contagem"
PROP_CELULA_DA_RAZAO = "<q-td :props=\"props\"><span class=\"sonda-razao\">{{ props.value }}</span></q-td>"
PROP_CELULA_DA_SITUACAO = (
    "<q-td :props=\"props\"><span :class=\"'sonda-etiqueta sonda-etiqueta-' + props.row.situacao_codigo\">"
    "{{ props.value }}</span></q-td>"
)
PROP_CELULA_DOS_TERMOS = (
    "<q-td :props=\"props\"><span v-for=\"termo in props.row.termos_lista\" :key=\"termo\" "
    "class=\"sonda-etiqueta sonda-termo\">{{ termo }}</span></q-td>"
)
PROP_CELULA_DO_ENDERECO = (
    "<q-td :props=\"props\"><q-btn flat dense no-caps label=\"Abrir\" aria-label=\"Abrir o vídeo no navegador\" "
    "@click.stop=\"$parent.$emit('abrir', props.row.endereco)\" /></q-td>"
)

# --- Palavras-chave e Descobrir (fatia 5) ---
CARTAO_DE_SECAO = "sonda-cartao sonda-cartao-de-secao"
TITULO_DO_CARTAO = "sonda-titulo-do-cartao"
LINHA_DE_CAMPOS = "sonda-linha-de-campos items-center"
CAMPO_MEDIO = "sonda-campo-medio"
AREA_DE_ENVIO = "sonda-area-de-envio"

# --- Cabeçalho de cada tela e painel de detalhe (ajustes pós-redesenho) ---
CABECALHO = "sonda-cabecalho items-center"
CABECALHO_TEXTOS = "sonda-cabecalho-textos"
TITULO_DA_TELA = "sonda-titulo-da-tela"
APOIO_DA_TELA = "sonda-apoio-da-tela"
ACOES_DO_CABECALHO = "sonda-acoes-do-cabecalho items-center"
GRADE_DA_RETENCAO = "sonda-grade-da-retencao"
GRADE_DAS_FONTES = "sonda-grade-das-fontes"
NOME_DA_FONTE = "sonda-nome-da-fonte"

# --- Ajuda da IA ---
GRADE_DE_DUAS_COLUNAS = "sonda-duas-colunas"
COLUNA_DA_GRADE = "sonda-coluna"
OPCAO_DO_PACOTE = "sonda-opcao-do-pacote"
PREVIA_DO_PACOTE = "sonda-previa"
CONTAGEM_DA_PREVIA = "sonda-contagem-da-previa"
CONTAGEM_EM_ALERTA = "sonda-contagem-da-previa sonda-contagem-em-alerta"

# --- Faixa de aviso do login (no topo de todas as telas) ---
FAIXA_DO_LOGIN = "sonda-nota sonda-nota-alerta sonda-faixa-do-login"

# --- Tamanhos ---------------------------------------------------------------------
TAMANHO_DO_SPINNER = "md"
TAMANHO_DA_JANELA = (1100, 720)
