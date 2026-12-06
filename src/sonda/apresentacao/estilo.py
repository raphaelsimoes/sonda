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

# --- Tamanhos ---------------------------------------------------------------------
TAMANHO_DO_SPINNER = "md"
TAMANHO_DA_JANELA = (1100, 720)
