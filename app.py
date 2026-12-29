import streamlit as st
import streamlit.components.v1 as components
import gspread
import base64
import json
import re
import time
import io
import urllib.request
import unicodedata
from pathlib import Path
from datetime import datetime, date, timedelta, timezone
from google.oauth2 import service_account
from fpdf import FPDF
from PIL import Image as PILImage

# Configuração da página - Centralizado e responsivo
st.set_page_config(
    page_title="Leitores Peregrinos",
    page_icon="https://i.ibb.co/j92LZnZJ/novo-logo-oficial.png",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# Sobrescreve o ícone usado em "Adicionar à Tela de Início" (iOS e Android),
# que por padrão usa o manifesto/ícone genérico do Streamlit, não o nosso logo.
components.html("""
    <script>
        try {
            var doc = window.parent.document;
            var iconUrl = "https://i.ibb.co/j92LZnZJ/novo-logo-oficial.png";

            // iOS (Safari "Adicionar à Tela de Início")
            var appleLink = doc.querySelector('link[rel="apple-touch-icon"]');
            if (!appleLink) {
                appleLink = doc.createElement('link');
                appleLink.rel = 'apple-touch-icon';
                doc.head.appendChild(appleLink);
            }
            appleLink.href = iconUrl;

            // Android/Chrome (manifesto PWA)
            var manifestObj = {
                name: "Leitores Peregrinos",
                short_name: "Leitores Peregrinos",
                start_url: window.parent.location.href,
                display: "standalone",
                background_color: "#FEFAE0",
                theme_color: "#5C3A21",
                icons: [
                    { src: iconUrl, sizes: "192x192", type: "image/png" },
                    { src: iconUrl, sizes: "512x512", type: "image/png" }
                ]
            };
            var blob = new Blob([JSON.stringify(manifestObj)], {type: 'application/json'});
            var manifestUrl = URL.createObjectURL(blob);

            var manifestLink = doc.querySelector('link[rel="manifest"]');
            if (!manifestLink) {
                manifestLink = doc.createElement('link');
                manifestLink.rel = 'manifest';
                doc.head.appendChild(manifestLink);
            }
            manifestLink.href = manifestUrl;
        } catch (e) {
            console.log("[ICON-DEBUG] erro:", e);
        }
    </script>
""", height=0)

# --- GERENCIAMENTO DE ESTADO DA SESSÃO ---
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user_name = ""
    st.session_state.user_profile = ""
    st.session_state.user_id = ""
    st.session_state.user_grupo = ""

if "pagina" not in st.session_state:
    st.session_state.pagina = "home"

if "ultima_pagina_rolada" not in st.session_state:
    st.session_state.ultima_pagina_rolada = None

# --- FUNÇÕES DE TRANSIÇÃO DE TELA (NATIVAS E RÁPIDAS) ---
def navegar_para(nome_pagina):
    st.session_state.pagina = nome_pagina

ID_SECRETARIA = "98"
PERFIL_SECRETARIA = "6"

def usuario_e_secretaria(perfil, user_id):
    """Perfil Secretaria: reconhecido pelo ID 98 (usuário 'Secretaria') ou pelo Perfil "6" na
    planilha — vale o que estiver cadastrado, sem exigir mexer no campo Perfil dela."""
    return str(user_id).strip() == ID_SECRETARIA or str(perfil).strip() == PERFIL_SECRETARIA

def efetuar_logout():
    st.session_state.logged_in = False
    st.session_state.user_name = ""
    st.session_state.user_profile = ""
    st.session_state.user_id = ""
    st.session_state.user_grupo = ""
    st.session_state.pagina = "home"

# --- FOLHA DE ESTILO GLOBAL (SEM PARAMETROS DE URL OU LINKS FALSOS) ---
st.markdown("""
    <style>
    /* Esconde a barra de ferramentas padrão do Streamlit (menu hambúrguer, rodapé, botão Deploy) */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    div[data-testid="stToolbar"] {visibility: hidden;}
    div[data-testid="stDecoration"] {visibility: hidden;}

    /* Forçar a largura ideal da página */
    .block-container {
        max-width: 700px !important;
        padding-top: 1.5rem !important;
        padding-bottom: 1.5rem !important;
    }
    
    /* Fundo Geral da Página (Marfim Quente) */
    .stApp {
        background-color: #FEFAE0 !important;
    }
    
    /* Ocultar elementos nativos do Streamlit */
    #MainMenu, footer, header {visibility: hidden !important;}
    
    /* Contêiner do Cabeçalho Superior Oficial */
    .cartao-superior-oficial {
        width: 100%;
        margin-bottom: 25px;
        display: flex;
        justify-content: center;
        align-items: center;
    }
    
    .imagem-layout-completo {
        width: 100% !important;
        height: auto !important;
        display: block;
        border-radius: 16px;
    }
    
    /* BARRA DE STATUS TERRACOTA UNIFICADA */
    .barra-status-alinhada {
        background-color: #EAB99F !important;
        border-radius: 20px !important;
        padding: 14px 20px !important;
        display: flex !important;
        justify-content: space-between !important;
        align-items: center !important;
        height: 56px !important;
        margin-bottom: 15px !important;
        box-shadow: 0 3px 6px rgba(0,0,0,0.05);
        width: 100%;
        box-sizing: border-box;
    }
    
    .texto-logado-interno {
        color: #3D2612 !important;
        font-weight: 700 !important;
        font-size: 16px !important;
        font-family: sans-serif;
    }

    /* POSICIONADOR DO BOTÃO SAIR NATIVO CHAVEADO (ao lado da barra, mesma altura) */
    .st-key-sair_wrapper {
        display: flex;
        align-items: center;
        justify-content: flex-end;
        height: 56px !important;
        margin-bottom: 15px !important;
    }

    .st-key-sair_wrapper button {
        background: #1C120C !important;
        color: #FFFFFF !important;
        border: 1px solid #3D2612 !important;
        border-radius: 25px !important;
        padding: 4px 24px !important;
        font-size: 15px !important;
        font-weight: bold !important;
        box-shadow: 0 4px 8px rgba(0,0,0,0.25) !important;
        height: 36px !important;
        width: auto !important;
    }
    
    .st-key-sair_wrapper button:hover {
        background: #2D1E15 !important;
    }

    /* DESTAQUE DO CAMPO "HORÁRIO DA MISSA" (Cadastrar Roteiro / Coletar Intenções) -
       chama atenção pra seleção, já que ela fica vazia por padrão (sem valor pré-selecionado) */
    .st-key-destaque_horario_roteiro,
    .st-key-destaque_horario_intencao {
        border: 3px solid #8C6D4F !important;
        border-radius: 14px !important;
        padding: 10px 12px !important;
        background-color: #FDF1DC !important;
        box-shadow: 0 0 0 3px rgba(140, 109, 79, 0.15) !important;
        margin-bottom: 10px !important;
    }

    /* ESTILIZAÇÃO DO PAINEL DO MENU (CINZA-GRAFITE) - AGORA EM COLUNA ÚNICA */
    .st-key-menu_grid {
        background-color: #4F5666 !important;
        border-radius: 16px !important;
        padding: 24px 16px !important;
        margin-bottom: 25px !important;
        box-shadow: inset 0 2px 6px rgba(0,0,0,0.2), 0 4px 10px rgba(0,0,0,0.1) !important;
    }
    
    /* RESOLUÇÃO VISUAL DOS BOTÕES INTERNOS (AZUL PETRÓLEO + DUPLO CONTORNO CHANFRADO BRONZE) */
    .stApp.stApp .st-key-menu_grid button,
    .stApp.stApp .st-key-menu_grid div.stLinkButton a {
        background: #0D1B2A !important;
        border: 3.5px solid #8C6D4F !important;
        outline: 1.5px solid #423224 !important;
        border-radius: 24px !important;
        padding: 12px 10px !important;
        font-size: 18px !important;
        font-weight: 700 !important;
        text-align: center !important;
        width: 100% !important;
        display: block !important;
        box-shadow: 0 4px 8px rgba(0,0,0,0.35), inset 0 1px 2px rgba(255,255,255,0.1) !important;
        font-family: sans-serif;
        text-decoration: none !important;
        box-sizing: border-box !important;
        height: auto !important;
        white-space: normal !important;
        line-height: 1.2 !important;
    }

    /* Cor do texto DENTRO do botão (o Streamlit envolve o rótulo do botão num stMarkdownContainer,
       então precisamos de mais especificidade do que a regra de texto de conteúdo abaixo) */
    .stApp.stApp .st-key-menu_grid button,
    .stApp.stApp .st-key-menu_grid button p,
    .stApp.stApp .st-key-menu_grid button div,
    .stApp.stApp .st-key-menu_grid button span,
    .stApp.stApp .st-key-menu_grid div.stLinkButton a,
    .stApp.stApp .st-key-menu_grid div.stLinkButton a p,
    .stApp.stApp .st-key-menu_grid div.stLinkButton a div,
    .stApp.stApp .st-key-menu_grid div.stLinkButton a span {
        color: #FFFFFF !important;
    }
    
    .stApp.stApp .st-key-menu_grid button:hover,
    .stApp.stApp .st-key-menu_grid div.stLinkButton a:hover {
        background: #15273C !important;
        border-color: #A38465 !important;
    }

    /* TÍTULO "Identificação do Leitor" (mesma paleta/estilo do cabeçalho oficial) */
    .titulo-identificacao {
        color: #5C3A21 !important;
        font-family: Georgia, 'Times New Roman', serif !important;
        font-weight: 700 !important;
        font-size: 34px !important;
        text-align: center;
        margin-bottom: 14px;
    }

    /* LABELS E TÍTULOS PADRÃO DO APP: sempre em tom escuro, mesmo se o celular estiver em modo escuro */
    .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6,
    .stApp label {
        color: #3D2612 !important;
    }

    /* ESPAÇAMENTO MAIS COMPACTO ENTRE OS EVENTOS (Escala Geral, Minha Escala, Aguardando Leitores) */
    .stApp hr {
        margin: 4px 0 !important;
    }
    div[data-testid="stElementContainer"] {
        margin-bottom: 0.2rem !important;
    }

    /* CAMPOS "Nome cadastrado" e "ID (Senha)" na tela de login: rótulo e texto digitado no mesmo tamanho do título */
    div[data-testid="stForm"] label {
        font-size: 22px !important;
        font-weight: 600 !important;
    }
    div[data-testid="stForm"] .stTextInput input {
        font-size: 22px !important;
        padding: 10px 12px !important;
    }

    /* TEXTO DE CONTEÚDO (descrições dos eventos em Escala Geral, Minha Escala, Aguardando Leitores etc.)
       Mira apenas o texto dentro de blocos de markdown/write - nunca o texto interno de botões. */
    .stApp div[data-testid="stMarkdownContainer"] p,
    .stApp div[data-testid="stMarkdownContainer"] li,
    .stApp div[data-testid="stMarkdownContainer"] {
        color: #3D2612 !important;
    }

    /* CAIXAS DE TEXTO (login e demais formulários): fundo branco, texto preto */
    .stTextInput input, .stTextArea textarea {
        background-color: #FFFFFF !important;
        color: #000000 !important;
        -webkit-text-fill-color: #000000 !important;
    }

    /* BOTÕES PADRÃO DO APP (Voltar ao Menu, Alterar, Salvar, Servir, Cancelar etc.) 
       Estes não têm key específico, então aplicamos um estilo legível (fundo escuro + texto dourado) */
    div[data-testid="stButton"] button {
        background-color: #0D1B2A !important;
        border: 1px solid #3D2612 !important;
        border-radius: 14px !important;
        font-weight: 600 !important;
    }
    .stApp.stApp div[data-testid="stButton"] button,
    .stApp.stApp div[data-testid="stButton"] button p,
    .stApp.stApp div[data-testid="stButton"] button div,
    .stApp.stApp div[data-testid="stButton"] button span {
        color: #FFFFFF !important;
    }
    div[data-testid="stButton"] button:hover {
        background-color: #15273C !important;
    }

    /* BOTÃO "Entrar" (login): no mesmo padrão visual dos botões do menu (pílula azul-petróleo + contorno bronze) */
    div[data-testid="stFormSubmitButton"] button {
        background-color: #0D1B2A !important;
        border: 3.5px solid #8C6D4F !important;
        outline: 1.5px solid #423224 !important;
        border-radius: 24px !important;
        padding: 12px 10px !important;
        font-size: 20px !important;
        font-weight: 700 !important;
        width: 100% !important;
        box-shadow: 0 4px 8px rgba(0,0,0,0.35), inset 0 1px 2px rgba(255,255,255,0.1) !important;
    }
    .stApp.stApp div[data-testid="stFormSubmitButton"] button,
    .stApp.stApp div[data-testid="stFormSubmitButton"] button p,
    .stApp.stApp div[data-testid="stFormSubmitButton"] button div,
    .stApp.stApp div[data-testid="stFormSubmitButton"] button span {
        color: #FFFFFF !important;
    }
    div[data-testid="stFormSubmitButton"] button:hover {
        background-color: #15273C !important;
        border-color: #A38465 !important;
    }

    /* O botão Sair e os botões do menu têm estilo próprio mais específico, então continuam intactos abaixo */
    .stApp.stApp .st-key-sair_wrapper button,
    .stApp.stApp .st-key-sair_wrapper button p,
    .stApp.stApp .st-key-sair_wrapper button div,
    .stApp.stApp .st-key-sair_wrapper button span {
        color: #FFFFFF !important;
    }
    </style>
""", unsafe_allow_html=True)

# --- CONEXÃO SEGURA COM O GOOGLE SHEETS ---
@st.cache_resource
def get_credentials():
    encoded_json = st.secrets["gcp_service_account"]["base64_json"]
    decoded_json = json.loads(base64.b64decode(encoded_json).decode('utf-8'))
    return service_account.Credentials.from_service_account_info(
        decoded_json,
        scopes=["https://www.googleapis.com/auth/spreadsheets"]
    )

def gravar_celula(ws, linha, coluna, valor):
    """Grava uma célula com proteção contra falhas passageiras do Google (cota por minuto 429 ou erros
    5xx): tenta de novo até 4 vezes, esperando um pouco mais a cada vez. Se ainda assim falhar, mostra
    na tela o motivo REAL informado pelo Google (o Streamlit Cloud esconde a mensagem de erros não
    tratados) e interrompe a tela, sem derrubar o app."""
    ultimo_erro = None
    for tentativa in range(4):
        try:
            return ws.update_cell(linha, coluna, valor)
        except gspread.exceptions.APIError as erro_api:
            ultimo_erro = erro_api
            try:
                codigo = int(erro_api.response.status_code)
            except Exception:
                codigo = 0
            if codigo in (429, 500, 502, 503, 504) and tentativa < 3:
                time.sleep(2 * (tentativa + 1))
                continue
            break
    try:
        dados_erro = ultimo_erro.response.json().get("error", {})
        motivo = f"{dados_erro.get('status', '')} {dados_erro.get('message', '')}".strip() or str(ultimo_erro)
        codigo_txt = dados_erro.get("code", "")
    except Exception:
        motivo, codigo_txt = str(ultimo_erro), ""
    try:
        celula_txt = f"aba {ws.title}, célula {gspread.utils.rowcol_to_a1(linha, coluna)}"
    except Exception:
        celula_txt = "célula desconhecida"
    st.error(f"Não foi possível gravar na planilha ({celula_txt}; código {codigo_txt}): {motivo}")
    st.caption("Se for \"limite de requisições\", aguarde 1 minuto e tente de novo.")
    st.stop()

def get_connection():
    creds = get_credentials()
    client = gspread.authorize(creds)
    return client.open_by_key("1RnwgFBWytspiM5eh5i0pgW2HXNRrwLXU4dYGXviDHlU")

@st.cache_data(ttl=60)
def carregar_dados_escala():
    try:
        sh = get_connection()
        ws_escala = sh.worksheet("Escala")
        return ws_escala.get_all_records()
    except Exception as e:
        st.error(f"Erro ao conectar com a base de dados: {e}")
        return []

@st.cache_data(ttl=60)
def obter_colunas_escala():
    """Lê o cabeçalho real da aba 'Escala' e devolve um dicionário
    {NOME_DA_COLUNA: índice da coluna (1-based, para uso com update_cell)}.
    Assim, o código nunca depende de qual posição cada coluna ocupa na planilha."""
    try:
        sh = get_connection()
        ws_escala = sh.worksheet("Escala")
        cabecalho = ws_escala.row_values(1)
        return {nome.strip().upper(): idx + 1 for idx, nome in enumerate(cabecalho) if nome.strip()}
    except Exception:
        return {}

@st.cache_data(ttl=60)
def obter_colunas_leitores():
    """Lê o cabeçalho real da aba 'Nomes dos Leitores' e devolve um dicionário
    {NOME_DA_COLUNA: índice da coluna (1-based)}. Protege o código contra
    mudanças de posição das colunas nessa aba."""
    try:
        sh = get_connection()
        ws_leitores = sh.worksheet("Nomes dos Leitores")
        cabecalho = ws_leitores.row_values(1)
        return {nome.strip().upper(): idx + 1 for idx, nome in enumerate(cabecalho) if nome.strip()}
    except Exception:
        return {}

@st.cache_data(ttl=60)
def obter_lista_leitores():
    try:
        sh = get_connection()
        ws_leitores = sh.worksheet("Nomes dos Leitores")
        dados = ws_leitores.get_all_values()
        leitores = []
        for row in dados[1:]:
            if len(row) > 0 and row[0].strip():
                leitores.append(row[0].strip())
        return sorted(leitores)
    except:
        return []

FUSO_BRASIL = timezone(timedelta(hours=-3))  # America/Sao_Paulo (sem horário de verão desde 2019)

def agora_brasil():
    """Hora atual no fuso de Brasília, independente do fuso do servidor onde o
    Streamlit Cloud roda (normalmente UTC) — evita carimbos de data/hora 'adiantados'."""
    return datetime.now(FUSO_BRASIL)

def normalizar_chave(txt):
    """Normaliza texto (remove acentos, espaços extras, maiúsculas/minúsculas) para comparações tolerantes."""
    txt = str(txt).strip()
    txt = unicodedata.normalize('NFKD', txt).encode('ASCII', 'ignore').decode('ASCII')
    return re.sub(r'\s+', ' ', txt).upper()

def remover_duplicados_preservando_ordem(linhas):
    """Remove nomes repetidos de uma lista de linhas, sem avisar ninguém (silencioso).
    Compara de forma tolerante (ignora acento, maiúscula/minúscula e espaços extras),
    mas mantém o texto original (com a grafia da primeira ocorrência) na saída."""
    vistos = set()
    resultado = []
    for linha_texto in linhas:
        chave = normalizar_chave(linha_texto)
        if chave and chave not in vistos:
            vistos.add(chave)
            resultado.append(linha_texto)
    return resultado

def normalizar_horario(txt):
    """Normaliza formatos de horário (10h, 10h00, 10:00, 10 horas...) para 'HH:MM'."""
    txt = str(txt).strip().lower().replace('horas', '').replace('h', ':').strip()
    txt = txt.rstrip(':').strip()
    if not txt:
        return ""
    partes = txt.split(':')
    try:
        h = int(partes[0].strip())
        m = int(partes[1].strip()) if len(partes) > 1 and partes[1].strip() != '' else 0
        return f"{h:02d}:{m:02d}"
    except (ValueError, IndexError):
        return txt

def eventos_em_ordem_cronologica(escala):
    """Retorna [(indice_original, row), ...] da Escala, ordenados por Data e depois Horário,
    do mais antigo pro mais novo. O índice original é preservado (necessário pra gravar
    de volta na linha certa da planilha), só a ORDEM DE EXIBIÇÃO muda."""
    def chave_ordenacao(item):
        _, row = item
        data_evento = extrair_data_evento(str(row.get('DIA', '')))
        horario_evento = normalizar_horario(row.get('HORARIO', ''))
        data_para_ordenar = data_evento if data_evento is not None else date.max
        return (data_para_ordenar, horario_evento)
    return sorted(enumerate(escala), key=chave_ordenacao)

@st.cache_data(ttl=60)
def obter_horarios_padrao():
    """Lê a aba 'Horarios_Padrao' (TIPO_DIA | HORARIO) e agrupa os horários por tipo de dia."""
    try:
        sh = get_connection()
        ws_hp = sh.worksheet("Horarios_Padrao")
        dados = ws_hp.get_all_records()
        horarios_por_tipo = {}
        for r in dados:
            tipo = str(r.get('TIPO_DIA', '')).strip().upper()
            horario = normalizar_horario(r.get('HORARIO', ''))
            if tipo and horario:
                horarios_por_tipo.setdefault(tipo, []).append(horario)
        for tipo in horarios_por_tipo:
            horarios_por_tipo[tipo] = sorted(set(horarios_por_tipo[tipo]))
        return horarios_por_tipo
    except Exception:
        return {}

# Programação especial de Natal: 24/12, 25/12, 31/12 e 01/01 têm missa às 18h (roteiros e intenções).
DATAS_PROGRAMACAO_NATAL = {(24, 12), (25, 12), (31, 12), (1, 1)}
HORARIO_PROGRAMACAO_NATAL = "18:00"

def horarios_disponiveis_para_data(data_selecionada, escala, horarios_padrao_data):
    """Lista fechada de horários possíveis para a data (sem digitação livre):
    1) Tenta pela tabela Horarios_Padrao (DOMINGO, SABADO, DIA_SEMANA, DIA4_SEMANA, DIA4_FDS);
    2) Se não achar, usa os horários já cadastrados na Escala para essa mesma data (ex: Solenidade)."""
    dia_semana = data_selecionada.weekday()  # Segunda=0 ... Domingo=6
    eh_fds = dia_semana in (5, 6)

    if data_selecionada.day == 4:
        tipo = "DIA4_FDS" if eh_fds else "DIA4_SEMANA"
    elif dia_semana == 6:
        tipo = "DOMINGO"
    elif dia_semana == 5:
        tipo = "SABADO"
    else:
        tipo = "DIA_SEMANA"

    # Programação especial de Natal: nessas datas existe também a missa das 18h.
    extras = {HORARIO_PROGRAMACAO_NATAL} if (data_selecionada.day, data_selecionada.month) in DATAS_PROGRAMACAO_NATAL else set()

    lista = horarios_padrao_data.get(tipo, [])
    if lista:
        return sorted(set(lista) | extras)

    horarios_reais = set(extras)
    for r in escala:
        d = extrair_data_evento(str(r.get('DIA', '')))
        if d == data_selecionada:
            h = normalizar_horario(r.get('HORARIO', ''))
            if h:
                horarios_reais.add(h)
    return sorted(horarios_reais)

@st.cache_data(ttl=60)
def obter_colunas_respostas():
    """Lê o cabeçalho real da aba 'Respostas' e devolve {versão normalizada do nome: índice 1-based}."""
    try:
        sh = get_connection()
        ws_resp = sh.worksheet("Respostas")
        cabecalho = ws_resp.row_values(1)
        return {normalizar_chave(nome): idx + 1 for idx, nome in enumerate(cabecalho) if nome.strip()}
    except Exception:
        return {}

def salvar_intencao(sh, data_str, horario_str, intencoes_dict):
    """Adiciona uma nova linha na aba 'Respostas', escrevendo cada valor na coluna certa
    pelo nome do cabeçalho (não por posição fixa). intencoes_dict: {nome_da_coluna: texto}.
    Confere o cabeçalho de novo (sem cache) e confirma que a linha realmente foi
    gravada, pra nunca falhar 'em silêncio'."""
    ws_resp = sh.worksheet("Respostas")

    # Nunca confia em cabeçalho em cache aqui: se a aba mudou (nova coluna, renomeada
    # etc.) nos últimos 60s, um cache antigo faria a gravação cair na coluna errada
    # ou sumir sem erro nenhum. Lê o cabeçalho direto da planilha nesse momento.
    obter_colunas_respostas.clear()
    cabecalho_real = ws_resp.row_values(1)
    colunas = {normalizar_chave(nome): idx + 1 for idx, nome in enumerate(cabecalho_real) if nome.strip()}

    if not colunas:
        raise Exception("Não foi possível ler o cabeçalho da aba 'Respostas' (linha 1 parece vazia).")

    # As duas colunas abaixo são indispensáveis: sem elas, a intenção fica
    # gravada mas não aparece em nenhum filtro de 'Ver Intenções'/relatório.
    col_data = colunas.get(normalizar_chave("Data"))
    col_horario = colunas.get(normalizar_chave("Horário da Missa"))
    faltando = []
    if not col_data:
        faltando.append("Data")
    if not col_horario:
        faltando.append("Horário da Missa")
    if faltando:
        raise Exception(
            f"A aba 'Respostas' não tem a(s) coluna(s) {', '.join(faltando)} no cabeçalho "
            f"(linha 1). Colunas encontradas: {', '.join(cabecalho_real)}"
        )

    tamanho_linha = max(colunas.values())
    linha = [""] * tamanho_linha

    def definir(nome_coluna, valor):
        idx = colunas.get(normalizar_chave(nome_coluna))
        if idx:
            linha[idx - 1] = valor

    definir("Carimbo de data/hora", agora_brasil().strftime("%d/%m/%Y %H:%M:%S"))
    definir("Data", data_str)
    definir("Horário da Missa", horario_str)
    for nome_coluna, valor in intencoes_dict.items():
        if valor:
            definir(nome_coluna, valor)

    # ws_resp.append_row já é a chamada que grava na planilha (Google Sheets API).
    # Se essa chamada não levantar exceção, a gravação foi aceita e confirmada pelo
    # próprio Google — não precisa (e não deve) ser confirmada relendo a planilha
    # em seguida, porque a leitura pode demorar um pouco mais que a escrita pra
    # refletir a mudança (atraso só de LEITURA, não de gravação); tentar validar
    # assim só gera falsos alarmes de "não foi salvo" quando na verdade já foi.
    # insert_data_option="INSERT_ROWS" é essencial: sem isso, a API do Google Sheets
    # usa o padrão OVERWRITE, que pode SOBRESCREVER a última linha existente da aba
    # em vez de inserir uma linha nova — foi isso que apagou remessas anteriores da
    # mesma data/horário, deixando só a última intenção enviada.
    resultado = ws_resp.append_row(linha, value_input_option="USER_ENTERED", insert_data_option="INSERT_ROWS")

    # Número da linha é só informativo (pra mensagem de sucesso); se não vier no
    # retorno da API por algum motivo, usa um valor aproximado sem travar o fluxo.
    try:
        faixa_atualizada = resultado.get("updates", {}).get("updatedRange", "")
        numero_linha = int(re.search(r"(\d+)(?::|$)", faixa_atualizada.split("!")[-1]).group(1))
    except Exception:
        numero_linha = None

    return numero_linha

# Categorias de intenção usadas no lançamento em lote (ADM): (rótulo na tela, nome da coluna
# na aba 'Respostas', key do campo). Mesma ordem usada em 'Coletar Intenções'.
CATEGORIAS_INTENCAO_LOTE = [
    ("Intenções pelas Almas", "Intenções pelas almas", "lote_almas"),
    ("Falecido(a) Hoje", "Falecido(a) Hoje", "lote_falecido"),
    ("Missa de Sétimo Dia", "Missa de sétimo dia", "lote_setimo"),
    ("Aniversário Natalício", "Aniversário Natalício", "lote_aniversario"),
    ("Bodas", "Bodas", "lote_bodas"),
    ("Intenções pela Saúde", "Intenções pela Saúde", "lote_saude"),
]

def listar_missas_periodo(data_inicio, data_fim, escala, horarios_padrao_data):
    """Todas as missas válidas entre data_inicio e data_fim (inclusive), pelo MESMO critério de
    'Coletar Intenções' (horarios_disponiveis_para_data: Horarios_Padrao, com fallback pra Escala).
    Retorna (missas, dias_sem_missa): missas = [(date, 'HH:MM'), ...] em ordem cronológica;
    dias_sem_missa = datas do período sem nenhum horário válido (ficam de fora do lote)."""
    missas = []
    dias_sem_missa = []
    dia = data_inicio
    while dia <= data_fim:
        horarios = horarios_disponiveis_para_data(dia, escala, horarios_padrao_data)
        if horarios:
            for h in horarios:
                missas.append((dia, h))
        else:
            dias_sem_missa.append(dia)
        dia += timedelta(days=1)
    return missas, dias_sem_missa

def salvar_intencoes_em_lote(sh, nome_coluna_categoria, texto, missas, carimbo=None):
    """Insere UM lote: o mesmo texto da categoria (nome_coluna_categoria) em todas as missas
    de 'missas' ([(date, 'HH:MM'), ...]), numa única chamada append_rows (uma linha nova por
    missa, na aba 'Respostas', gravando cada valor pela coluna do cabeçalho — nunca por posição).
    Retorna (primeira_linha, ultima_linha), informativas (None se a API não devolver a faixa).
    Qualquer falha propaga como exceção (o chamador registra no relatório e segue pro próximo lote)."""
    ws_resp = sh.worksheet("Respostas")

    # Cabeçalho sempre lido direto da planilha nesse momento (nunca do cache).
    obter_colunas_respostas.clear()
    cabecalho_real = ws_resp.row_values(1)
    colunas = {normalizar_chave(nome): idx + 1 for idx, nome in enumerate(cabecalho_real) if nome.strip()}
    if not colunas:
        raise Exception("Não foi possível ler o cabeçalho da aba 'Respostas' (linha 1 parece vazia).")

    col_data = colunas.get(normalizar_chave("Data"))
    col_horario = colunas.get(normalizar_chave("Horário da Missa"))
    col_categoria = colunas.get(normalizar_chave(nome_coluna_categoria))
    faltando = []
    if not col_data:
        faltando.append("Data")
    if not col_horario:
        faltando.append("Horário da Missa")
    if not col_categoria:
        faltando.append(nome_coluna_categoria)
    if faltando:
        raise Exception(
            f"A aba 'Respostas' não tem a(s) coluna(s) {', '.join(faltando)} no cabeçalho "
            f"(linha 1). Colunas encontradas: {', '.join(cabecalho_real)}"
        )

    col_carimbo = colunas.get(normalizar_chave("Carimbo de data/hora"))
    # O carimbo do lote é o que permite achá-lo de novo depois (tela "Lotes de Intenções"),
    # por isso o chamador pode passar o mesmo valor que registra no histórico.
    carimbo = carimbo or agora_brasil().strftime("%d/%m/%Y %H:%M:%S")
    tamanho_linha = max(colunas.values())

    linhas = []
    for data_missa, horario_missa in missas:
        linha = [""] * tamanho_linha
        if col_carimbo:
            linha[col_carimbo - 1] = carimbo
        linha[col_data - 1] = data_missa.strftime("%d/%m/%Y")
        linha[col_horario - 1] = horario_missa
        linha[col_categoria - 1] = texto
        linhas.append(linha)

    if not linhas:
        return None, None

    # INSERT_ROWS é essencial (ver salvar_intencao): sem isso o padrão OVERWRITE da API
    # pode sobrescrever linhas existentes em vez de inserir novas.
    resultado = ws_resp.append_rows(linhas, value_input_option="USER_ENTERED", insert_data_option="INSERT_ROWS")

    try:
        faixa = resultado.get("updates", {}).get("updatedRange", "").split("!")[-1]
        numeros = [int(n) for n in re.findall(r"\d+", faixa)]
        return (numeros[0], numeros[-1]) if numeros else (None, None)
    except Exception:
        return None, None

# --- HISTÓRICO E EXCLUSÃO DE LOTES (aba 'Lotes_Intencoes') ---
# Cada lote criado em "Intenções em Lote" é registrado nessa aba. Como as linhas da aba
# 'Respostas' mudam de posição (exclusão automática de missas passadas, exclusões manuais),
# o lote NÃO é localizado por número de linha, e sim pelo conteúdo: mesmo carimbo de
# data/hora + mesma categoria com o mesmo texto + uma das missas do lote.
NOME_ABA_LOTES = "Lotes_Intencoes"
CABECALHO_LOTES = ["ID_LOTE", "CRIADO_EM", "CRIADO_POR", "CATEGORIA", "COLUNA", "PERIODO_INICIO",
                   "PERIODO_FIM", "QTD_MISSAS", "QTD_NOMES", "MISSAS", "TEXTO", "STATUS",
                   "EXCLUIDO_EM", "EXCLUIDO_POR"]

def obter_ou_criar_aba_lotes(sh):
    """Retorna a worksheet de histórico de lotes, criando-a (com cabeçalho) se não existir."""
    try:
        return sh.worksheet(NOME_ABA_LOTES)
    except gspread.exceptions.WorksheetNotFound:
        ws_nova = sh.add_worksheet(title=NOME_ABA_LOTES, rows=200, cols=len(CABECALHO_LOTES))
        ws_nova.update('A1', [CABECALHO_LOTES])
        return ws_nova

def registrar_lote(sh, id_lote, carimbo, usuario, categoria, coluna, data_inicio, data_fim, missas, qtd_nomes, texto):
    """Registra um lote recém-criado no histórico (valores como texto puro, sem conversão do Sheets)."""
    ws_lotes = obter_ou_criar_aba_lotes(sh)
    cabecalho = ws_lotes.row_values(1)
    valores = {
        "ID_LOTE": id_lote,
        "CRIADO_EM": carimbo,
        "CRIADO_POR": usuario,
        "CATEGORIA": categoria,
        "COLUNA": coluna,
        "PERIODO_INICIO": data_inicio.strftime("%d/%m/%Y"),
        "PERIODO_FIM": data_fim.strftime("%d/%m/%Y"),
        "QTD_MISSAS": str(len(missas)),
        "QTD_NOMES": str(qtd_nomes),
        "MISSAS": "; ".join(f"{d.strftime('%d/%m/%Y')} {h}" for d, h in missas),
        "TEXTO": texto,
        "STATUS": "ATIVO",
        "EXCLUIDO_EM": "",
        "EXCLUIDO_POR": "",
    }
    linha = [valores.get(nome.strip().upper(), "") for nome in cabecalho]
    ws_lotes.append_row(linha, value_input_option="RAW", insert_data_option="INSERT_ROWS")

def listar_lotes(sh):
    """Lê o histórico e devolve uma lista de dicts (chaves do CABECALHO_LOTES), do mais novo pro
    mais antigo. Aba ainda inexistente = nenhum lote registrado."""
    try:
        ws_lotes = sh.worksheet(NOME_ABA_LOTES)
    except gspread.exceptions.WorksheetNotFound:
        return []
    valores = ws_lotes.get_all_values()
    if not valores:
        return []
    cabecalho = [c.strip().upper() for c in valores[0]]
    lotes = []
    for linha in valores[1:]:
        if not any(str(c).strip() for c in linha):
            continue
        lote = {nome: (linha[i].strip() if i < len(linha) else "") for i, nome in enumerate(cabecalho)}
        if lote.get("ID_LOTE"):
            lotes.append(lote)
    lotes.sort(key=lambda l: l["ID_LOTE"], reverse=True)
    return lotes

def _normalizar_carimbo(txt):
    """'14/10/2026 12:30:00' (ou variações que o Sheets exibe) -> tupla comparável."""
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})[ T]+(\d{1,2}):(\d{2})(?::(\d{2}))?", str(txt))
    if m:
        d, mes, a, h, mi, s = m.groups()
        return (int(d), int(mes), int(a), int(h), int(mi), int(s or 0))
    return str(txt).strip()

def _normalizar_texto_lote(txt):
    return " ".join(str(txt).split())

def missas_do_lote(lote):
    """'14/10/2026 19:00; 15/10/2026 19:00' -> {(date, 'HH:MM'), ...}"""
    resultado = set()
    for parte in str(lote.get("MISSAS", "")).split(";"):
        parte = parte.strip()
        if not parte:
            continue
        data_txt, _, hora_txt = parte.partition(" ")
        d = extrair_data_evento(data_txt)
        if d:
            resultado.add((d, normalizar_horario(hora_txt)))
    return resultado

def localizar_linhas_do_lote(valores_respostas, lote):
    """Números (1-based) das linhas da aba 'Respostas' que pertencem ao lote, hoje.
    valores_respostas = ws.get_all_values(). Exige carimbo igual E categoria com o mesmo texto
    E data/horário de uma das missas do lote — nada que não seja do lote é tocado."""
    if not valores_respostas:
        return []
    colunas = {normalizar_chave(nome): idx for idx, nome in enumerate(valores_respostas[0]) if nome.strip()}
    idx_carimbo = colunas.get(normalizar_chave("Carimbo de data/hora"))
    idx_data = colunas.get(normalizar_chave("Data"))
    idx_horario = colunas.get(normalizar_chave("Horário da Missa"))
    idx_categoria = colunas.get(normalizar_chave(lote.get("COLUNA", "")))
    if None in (idx_carimbo, idx_data, idx_horario, idx_categoria):
        raise Exception("A aba 'Respostas' não tem todas as colunas necessárias (Carimbo de data/hora, Data, "
                        f"Horário da Missa e '{lote.get('COLUNA', '')}') para localizar o lote.")

    carimbo_alvo = _normalizar_carimbo(lote.get("CRIADO_EM", ""))
    texto_alvo = _normalizar_texto_lote(lote.get("TEXTO", ""))
    missas = missas_do_lote(lote)

    def celula(linha, idx):
        return linha[idx] if idx < len(linha) else ""

    encontradas = []
    for numero, linha in enumerate(valores_respostas[1:], start=2):
        if _normalizar_carimbo(celula(linha, idx_carimbo)) != carimbo_alvo:
            continue
        if _normalizar_texto_lote(celula(linha, idx_categoria)) != texto_alvo:
            continue
        d = extrair_data_evento(celula(linha, idx_data))
        h = normalizar_horario(celula(linha, idx_horario))
        if (d, h) in missas:
            encontradas.append(numero)
    return encontradas

def excluir_lote(sh, lote, usuario):
    """Apaga da aba 'Respostas' as linhas do lote (uma única chamada batch_update, de baixo pra
    cima) e marca o lote como EXCLUÍDO no histórico (o registro é mantido). Retorna quantas linhas apagou."""
    ws_resp = sh.worksheet("Respostas")
    # Lê de novo AGORA: a posição das linhas pode ter mudado desde que a tela foi desenhada.
    linhas = localizar_linhas_do_lote(ws_resp.get_all_values(), lote)

    if linhas:
        # Junta linhas consecutivas em faixas e apaga da última pra primeira (índices não deslocam).
        faixas = []
        for n in sorted(linhas):
            if faixas and n == faixas[-1][1] + 1:
                faixas[-1][1] = n
            else:
                faixas.append([n, n])
        pedidos = [
            {"deleteDimension": {"range": {"sheetId": ws_resp.id, "dimension": "ROWS",
                                            "startIndex": ini - 1, "endIndex": fim}}}
            for ini, fim in reversed(faixas)
        ]
        sh.batch_update({"requests": pedidos})

    ws_lotes = sh.worksheet(NOME_ABA_LOTES)
    valores_lotes = ws_lotes.get_all_values()
    cabecalho = [c.strip().upper() for c in valores_lotes[0]]
    col_id = cabecalho.index("ID_LOTE")
    for numero, linha in enumerate(valores_lotes[1:], start=2):
        if len(linha) > col_id and linha[col_id].strip() == lote["ID_LOTE"]:
            for nome_col, valor in (("STATUS", "EXCLUÍDO"),
                                    ("EXCLUIDO_EM", agora_brasil().strftime("%d/%m/%Y %H:%M:%S")),
                                    ("EXCLUIDO_POR", usuario)):
                if nome_col in cabecalho:
                    gravar_celula(ws_lotes, numero, cabecalho.index(nome_col) + 1, valor)
            break
    return len(linhas)

# --- MANUAIS / ORIENTAÇÕES PARA OS LEITORES (aba 'Manuais') ---
# Mesmo molde dos Roteiros: o ADM cadastra um título + link do PDF (Menu ADM > Inserir Manuais);
# todos os leitores abrem o PDF pelo botão "Orientações para os leitores".
NOME_ABA_MANUAIS = "Manuais"
CABECALHO_MANUAIS = ["ID", "TITULO", "LINK", "CRIADO_EM", "CRIADO_POR"]

def obter_ou_criar_aba_manuais(sh):
    """Retorna a worksheet 'Manuais', criando-a (com cabeçalho) se ainda não existir."""
    try:
        return sh.worksheet(NOME_ABA_MANUAIS)
    except gspread.exceptions.WorksheetNotFound:
        ws_nova = sh.add_worksheet(title=NOME_ABA_MANUAIS, rows=100, cols=len(CABECALHO_MANUAIS))
        ws_nova.update(values=[CABECALHO_MANUAIS], range_name="A1")
        return ws_nova

@st.cache_data(ttl=60)
def obter_manuais():
    """Lista [{ID, TITULO, LINK, ...}] na ordem de cadastro; vazia se a aba não existe ou a leitura falha."""
    try:
        sh = get_connection()
        valores = sh.worksheet(NOME_ABA_MANUAIS).get_all_values()
    except Exception:
        return []
    if not valores:
        return []
    cabecalho = [c.strip().upper() for c in valores[0]]
    manuais = []
    for linha in valores[1:]:
        manual = {nome: (linha[i].strip() if i < len(linha) else "") for i, nome in enumerate(cabecalho)}
        if manual.get("ID") and manual.get("TITULO") and manual.get("LINK"):
            manuais.append(manual)
    return manuais

def salvar_manual(sh, titulo, link, usuario):
    """Cadastra um manual (título + link do PDF). Retorna o ID. Gravação RAW (texto puro)."""
    titulo = titulo.strip()
    link = link.strip()
    if not titulo:
        raise ValueError("Informe o título do manual.")
    if not link.lower().startswith(("http://", "https://")):
        raise ValueError("Informe o link do PDF (começando com https://).")
    if "/folders/" in link.lower():
        raise ValueError("Esse link é de uma PASTA. Use o link do arquivo (ou de uma página).")
    if "drive.google.com" in link.lower():
        baixar_pdf_manual(link)  # arquivo do Drive: confere que é um PDF acessível (ValueError se não for)
    # Qualquer outro link https (ex.: página de orientações) é aceito como está e abre direto numa nova aba.
    ws = obter_ou_criar_aba_manuais(sh)
    agora = agora_brasil().strftime("%d/%m/%Y %H:%M:%S")
    novo_id = "M" + agora_brasil().strftime("%Y%m%d%H%M%S")
    linha = {"ID": novo_id, "TITULO": titulo, "LINK": link, "CRIADO_EM": agora, "CRIADO_POR": usuario}
    cabecalho = [c.strip().upper() for c in ws.row_values(1)]
    ws.append_row([linha.get(nome, "") for nome in cabecalho],
                  value_input_option="RAW", insert_data_option="INSERT_ROWS")
    return novo_id

def excluir_manual(sh, id_manual):
    """Apaga a linha do manual. Retorna True se achou e apagou."""
    ws = obter_ou_criar_aba_manuais(sh)
    valores = ws.get_all_values()
    cabecalho = [c.strip().upper() for c in valores[0]]
    col_id = cabecalho.index("ID")
    for numero, linha in enumerate(valores[1:], start=2):
        if len(linha) > col_id and linha[col_id].strip() == id_manual:
            ws.delete_rows(numero)
            return True
    return False

def extrair_id_arquivo_drive(link):
    """ID do arquivo num link do Google Drive (…/file/d/ID/…, …?id=ID). None se não achar
    (inclui links de PASTA, que não apontam para um arquivo)."""
    link = (link or "").strip()
    if "/folders/" in link:
        return None
    m = re.search(r"/file/d/([A-Za-z0-9_-]{10,})", link) or re.search(r"[?&]id=([A-Za-z0-9_-]{10,})", link)
    return m.group(1) if m else None

@st.cache_data(ttl=3600, show_spinner=False)
def baixar_pdf_manual(link):
    """Baixa os bytes do PDF a partir do link do Drive (o arquivo precisa estar compartilhado
    como 'qualquer pessoa com o link'). Levanta ValueError com mensagem clara se não der."""
    import requests
    id_arquivo = extrair_id_arquivo_drive(link)
    if not id_arquivo:
        raise ValueError("Esse link aponta para uma pasta ou não é de um arquivo do Drive. "
                         "Abra o PDF no Drive, clique em Compartilhar > Copiar link e cole aqui.")
    try:
        resp = requests.get("https://drive.google.com/uc", params={"export": "download", "id": id_arquivo},
                            timeout=30, allow_redirects=True)
    except Exception as erro:
        raise ValueError(f"Não foi possível acessar o Drive: {erro}")
    if resp.status_code != 200 or not resp.content.startswith(b"%PDF"):
        raise ValueError("Não consegui baixar um PDF desse link. Confirme que o arquivo é um PDF e que o "
                         "compartilhamento está como \"Qualquer pessoa com o link\".")
    return resp.content

def url_abrir_manual(link):
    """Endereço de download direto do PDF no Drive: ao tocar, o navegador baixa o arquivo e o oferece
    para abrir (no celular, "Abrir" no aviso de download; no computador, na barra de downloads).
    Sem ID de arquivo reconhecível, devolve o link como foi digitado."""
    id_arquivo = extrair_id_arquivo_drive(link)
    return f"https://drive.google.com/uc?export=download&id={id_arquivo}" if id_arquivo else link

@st.cache_data(ttl=60)
def obter_roteiros():
    try:
        sh = get_connection()
        ws_roteiros = sh.worksheet("Roteiros")
        dados = ws_roteiros.get_all_records()
        roteiros = {}
        for r in dados:
            data_str = str(r.get('DIA', '')).strip()
            horario_str = normalizar_horario(r.get('HORARIO', ''))
            link = str(r.get('LINK', '')).strip()
            if data_str and link:
                roteiros[(data_str, horario_str)] = link
        return roteiros
    except Exception:
        return {}

def salvar_roteiro(sh, data_str, horario_str, link):
    ws_roteiros = sh.worksheet("Roteiros")
    dados = ws_roteiros.get_all_values()
    horario_norm = normalizar_horario(horario_str)
    for idx, row in enumerate(dados[1:], start=2):
        if len(row) > 1 and row[0].strip() == data_str and normalizar_horario(row[1]) == horario_norm:
            gravar_celula(ws_roteiros, idx, 3, link)
            return
    ws_roteiros.append_row([data_str, horario_str, link])

def excluir_roteiro(sh, data_str, horario_str):
    ws_roteiros = sh.worksheet("Roteiros")
    dados = ws_roteiros.get_all_values()
    horario_norm = normalizar_horario(horario_str)
    for idx, row in enumerate(dados[1:], start=2):
        if len(row) > 1 and row[0].strip() == data_str and normalizar_horario(row[1]) == horario_norm:
            ws_roteiros.delete_rows(idx)
            return True
    return False

MENSAGEM_PENALIDADE_PADRAO = "Atenção: você foi advertido(a) por uma falta. Na próxima falta sem aviso prévio, você ficará suspenso(a) por 30 dias."

@st.cache_data(ttl=60)
def obter_penalidades():
    try:
        sh = get_connection()
        ws_pen = sh.worksheet("Penalidades")
        dados = ws_pen.get_all_records()
        penalidades = {}
        for r in dados:
            leitor = str(r.get('LEITOR', '')).strip()
            mensagem = str(r.get('MENSAGEM', '')).strip()
            if leitor:
                penalidades[leitor.upper()] = mensagem or MENSAGEM_PENALIDADE_PADRAO
        return penalidades
    except Exception:
        return {}

def registrar_penalidade(sh, leitor):
    ws_pen = sh.worksheet("Penalidades")
    dados = ws_pen.get_all_values()
    for row in dados[1:]:
        if len(row) > 0 and row[0].strip().upper() == leitor.strip().upper():
            return  # já existe uma penalidade pendente para esse leitor
    ws_pen.append_row([leitor, MENSAGEM_PENALIDADE_PADRAO])

def consumir_penalidade(sh, leitor):
    """Remove a penalidade após ser exibida uma vez ao leitor; incrementa o Contador de Faltas
    e registra o timestamp do aviso na coluna Data-aviso, na aba 'Nomes dos Leitores'.
    Retorna a mensagem, se havia alguma."""
    ws_pen = sh.worksheet("Penalidades")
    dados = ws_pen.get_all_values()
    for idx, row in enumerate(dados[1:], start=2):
        if len(row) > 0 and row[0].strip().upper() == leitor.strip().upper():
            mensagem = row[1].strip() if len(row) > 1 and row[1].strip() else MENSAGEM_PENALIDADE_PADRAO
            ws_pen.delete_rows(idx)

            try:
                ws_leitores = sh.worksheet("Nomes dos Leitores")
                leitores_rows = ws_leitores.get_all_values()
                colunas_leit = obter_colunas_leitores()
                col_nome = colunas_leit.get('NOME', 1) - 1
                col_faltas = colunas_leit.get('CONTADOR DE FALTAS')
                col_data_aviso = colunas_leit.get('DATA_AVISO') or colunas_leit.get('DATA-AVISO')
                for r_idx, l_row in enumerate(leitores_rows[1:], start=2):
                    if len(l_row) > col_nome and l_row[col_nome].strip().upper() == leitor.strip().upper():
                        if col_faltas:
                            faltas_atual = l_row[col_faltas - 1].strip() if len(l_row) >= col_faltas and l_row[col_faltas - 1].strip().isdigit() else "0"
                            novo_faltas = int(faltas_atual) + 1
                            gravar_celula(ws_leitores, r_idx, col_faltas, str(novo_faltas))
                        if col_data_aviso:
                            timestamp_aviso = agora_brasil().strftime("%d/%m/%Y %H:%M")
                            gravar_celula(ws_leitores, r_idx, col_data_aviso, timestamp_aviso)
                        break
            except Exception:
                pass

            return mensagem
    return None

@st.cache_data(ttl=60)
def obter_suspensoes():
    try:
        sh = get_connection()
        ws_sus = sh.worksheet("Suspensoes")
        dados = ws_sus.get_all_records()
        suspensoes = {}
        for r in dados:
            leitor = str(r.get('LEITOR', '')).strip()
            data_inicio_str = str(r.get('DATA_INICIO', '')).strip()
            motivo = str(r.get('MOTIVO', '')).strip()
            if leitor and data_inicio_str:
                try:
                    data_inicio = datetime.strptime(data_inicio_str, "%d/%m/%Y").date()
                    data_fim = data_inicio + timedelta(days=30)
                    suspensoes[leitor.upper()] = {"data_fim": data_fim, "motivo": motivo}
                except ValueError:
                    pass
        return suspensoes
    except Exception:
        return {}

def registrar_suspensao(sh, leitor, motivo=""):
    ws_sus = sh.worksheet("Suspensoes")
    dados = ws_sus.get_all_values()
    hoje_str = date.today().strftime("%d/%m/%Y")
    for idx, row in enumerate(dados[1:], start=2):
        if len(row) > 0 and row[0].strip().upper() == leitor.strip().upper():
            gravar_celula(ws_sus, idx, 2, hoje_str)
            gravar_celula(ws_sus, idx, 3, motivo)
            return
    ws_sus.append_row([leitor, hoje_str, motivo])

def remover_suspensao(sh, leitor):
    ws_sus = sh.worksheet("Suspensoes")
    dados = ws_sus.get_all_values()
    for idx, row in enumerate(dados[1:], start=2):
        if len(row) > 0 and row[0].strip().upper() == leitor.strip().upper():
            ws_sus.delete_rows(idx)
            return True
    return False

def leitor_esta_suspenso(nome, suspensoes_data):
    """Retorna um dict {'data_fim': date, 'motivo': str} se o leitor estiver suspenso, ou None."""
    info = suspensoes_data.get(nome.strip().upper())
    if info and date.today() <= info["data_fim"]:
        return info
    return None

@st.cache_data(ttl=60)
def obter_bloqueados():
    """Retorna o conjunto de IDs bloqueados (impedidos de logar)."""
    try:
        sh = get_connection()
        ws_bloq = sh.worksheet("Usuarios_Bloqueados")
        dados = ws_bloq.get_all_records()
        return {str(r.get('ID', '')).strip() for r in dados if str(r.get('ID', '')).strip()}
    except Exception:
        return set()

def bloquear_usuario(sh, id_usuario):
    ws_bloq = sh.worksheet("Usuarios_Bloqueados")
    dados = ws_bloq.get_all_values()
    for row in dados[1:]:
        if len(row) > 0 and row[0].strip() == id_usuario.strip():
            return  # já está bloqueado
    ws_bloq.append_row([id_usuario.strip(), date.today().strftime("%d/%m/%Y")])

def desbloquear_usuario(sh, id_usuario):
    ws_bloq = sh.worksheet("Usuarios_Bloqueados")
    dados = ws_bloq.get_all_values()
    for idx, row in enumerate(dados[1:], start=2):
        if len(row) > 0 and row[0].strip() == id_usuario.strip():
            ws_bloq.delete_rows(idx)
            return True
    return False

@st.cache_data(ttl=60)
def obter_datas_travadas():
    """Lê a aba 'Trava_Escala' (DATA, MOTIVO) e devolve {date: motivo}.
    Um dia travado impede leitores comuns de se escalarem (Servir) em QUALQUER
    horário/função daquele dia; o ADM continua podendo alterar normalmente."""
    try:
        sh = get_connection()
        ws_trava = sh.worksheet("Trava_Escala")
        dados = ws_trava.get_all_records()
        travadas = {}
        for r in dados:
            data_str = str(r.get('DATA', '')).strip()
            motivo = str(r.get('MOTIVO', '')).strip()
            if data_str:
                try:
                    data_obj = datetime.strptime(data_str, "%d/%m/%Y").date()
                    travadas[data_obj] = motivo
                except ValueError:
                    continue
        return travadas
    except Exception:
        return {}

def obter_ou_criar_aba_trava(sh):
    """Retorna a worksheet 'Trava_Escala', criando-a (com cabeçalho DATA/MOTIVO)
    se ainda não existir na planilha — evita que o ADM tome um erro só porque
    a aba nova ainda não foi criada manualmente na planilha do Google Sheets."""
    try:
        return sh.worksheet("Trava_Escala")
    except gspread.exceptions.WorksheetNotFound:
        ws_nova = sh.add_worksheet(title="Trava_Escala", rows=100, cols=2)
        ws_nova.update('A1', [["DATA", "MOTIVO"]])
        return ws_nova

def travar_dia(sh, data_str, motivo=""):
    """Adiciona (ou atualiza o motivo de) um dia travado na aba 'Trava_Escala'."""
    ws_trava = obter_ou_criar_aba_trava(sh)
    dados = ws_trava.get_all_values()
    for idx, row in enumerate(dados[1:], start=2):
        if len(row) > 0 and row[0].strip() == data_str.strip():
            gravar_celula(ws_trava, idx, 2, motivo)
            return
    ws_trava.append_row([data_str, motivo])

def destravar_dia(sh, data_str):
    ws_trava = obter_ou_criar_aba_trava(sh)
    dados = ws_trava.get_all_values()
    for idx, row in enumerate(dados[1:], start=2):
        if len(row) > 0 and row[0].strip() == data_str.strip():
            ws_trava.delete_rows(idx)
            return True
    return False

def dia_esta_travado(data_evento, datas_travadas):
    """Retorna o motivo (string, pode ser vazia) se o dia estiver travado, ou None."""
    if data_evento is None:
        return None
    if data_evento in datas_travadas:
        return datas_travadas[data_evento]
    return None

# --- FUNÇÕES DE VALIDAÇÃO E REGRAS DE NEGÓCIO ---
def usuario_ja_escalado_no_dia(escala, data_alvo, nome_usuario):
    for r in escala:
        if str(r.get('DIA', '')).strip() == str(data_alvo).strip():
            if (str(r.get('COMENTARISTA', '')).strip().upper() == nome_usuario.strip().upper() or 
                str(r.get('LEITURA1', '')).strip().upper() == nome_usuario.strip().upper() or 
                str(r.get('LEITURA2', '')).strip().upper() == nome_usuario.strip().upper()):
                return True
    return False

def contar_servicos_no_mes(escala, nome_usuario, data_referencia):
    """Conta quantas vezes nome_usuario já está escalado no MESMO MÊS/ANO de data_referencia."""
    count = 0
    for r in escala:
        data_evento = extrair_data_evento(str(r.get('DIA', '')))
        if data_evento is None or data_referencia is None:
            continue
        if data_evento.month != data_referencia.month or data_evento.year != data_referencia.year:
            continue
        if str(r.get('COMENTARISTA', '')).strip().upper() == nome_usuario.strip().upper():
            count += 1
        if str(r.get('LEITURA1', '')).strip().upper() == nome_usuario.strip().upper():
            count += 1
        if str(r.get('LEITURA2', '')).strip().upper() == nome_usuario.strip().upper():
            count += 1
    return count

# --- LIMITES DE SERVIÇO (gerenciados pelo ADM em Menu ADM > Limites de Serviço) ---
# Aba "Limites_Servico": TIPO (LEITOR / COMENTARISTA), PADRAO, TEMPORARIO, VIGENCIA_FIM.
# O limite temporário vale até a data de VIGENCIA_FIM (inclusive) e sobrepõe o padrão; depois dela,
# o app volta sozinho ao limite padrão. Sem a aba, valem os padrões iniciais abaixo.
LIMITE_SERVICOS_NO_MES_PADRAO = 2          # padrão inicial do leitor (perfil 1)
LIMITE_SERVICOS_NO_MES_COMENTARISTA = 4    # padrão inicial do comentarista (perfil 2)
TIPOS_LIMITE = ("LEITOR", "COMENTARISTA")
CABECALHO_LIMITES = ["TIPO", "PADRAO", "TEMPORARIO", "VIGENCIA_FIM"]

def _limites_iniciais():
    return {
        "LEITOR": {"padrao": LIMITE_SERVICOS_NO_MES_PADRAO, "temp": None, "fim": None},
        "COMENTARISTA": {"padrao": LIMITE_SERVICOS_NO_MES_COMENTARISTA, "temp": None, "fim": None},
    }

def _para_int_ou_none(v):
    try:
        t = str(v).strip()
        return int(float(t)) if t != "" else None
    except (ValueError, TypeError):
        return None

def _para_data_ou_none(v):
    t = str(v).strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d/%m/%y"):
        try:
            return datetime.strptime(t, fmt).date()
        except ValueError:
            continue
    return None

@st.cache_data(ttl=60)
def obter_limites_servico():
    """Lê a aba 'Limites_Servico' e devolve {'LEITOR': {padrao, temp, fim}, 'COMENTARISTA': {...}}.
    Se a aba não existir (ou der erro), devolve os padrões iniciais, sem limite temporário."""
    limites = _limites_iniciais()
    try:
        sh = get_connection()
        ws = sh.worksheet("Limites_Servico")
        for r in ws.get_all_records():
            tipo = str(r.get("TIPO", "")).strip().upper()
            if tipo not in limites:
                continue
            padrao = _para_int_ou_none(r.get("PADRAO"))
            if padrao is not None and padrao >= 0:
                limites[tipo]["padrao"] = padrao
            limites[tipo]["temp"] = _para_int_ou_none(r.get("TEMPORARIO"))
            limites[tipo]["fim"] = _para_data_ou_none(r.get("VIGENCIA_FIM"))
    except Exception:
        pass
    return limites

def limite_vigente(tipo, limites=None, hoje=None):
    """Limite mensal em vigor HOJE para 'LEITOR' ou 'COMENTARISTA': o temporário, se ainda dentro
    da vigência (até a data final, inclusive); senão, o padrão. Retorna (valor, eh_temporario)."""
    limites = limites if limites is not None else obter_limites_servico()
    hoje = hoje or agora_brasil().date()
    L = limites[tipo]
    if L["temp"] is not None and L["fim"] is not None and hoje <= L["fim"]:
        return L["temp"], True
    return L["padrao"], False

def obter_ou_criar_aba_limites(sh):
    """Retorna a worksheet 'Limites_Servico', criando-a com os padrões iniciais se não existir."""
    try:
        return sh.worksheet("Limites_Servico")
    except gspread.exceptions.WorksheetNotFound:
        ws = sh.add_worksheet(title="Limites_Servico", rows=10, cols=4)
        ini = _limites_iniciais()
        ws.update('A1', [CABECALHO_LIMITES,
                         ["LEITOR", ini["LEITOR"]["padrao"], "", ""],
                         ["COMENTARISTA", ini["COMENTARISTA"]["padrao"], "", ""]])
        return ws

def salvar_limite_servico(sh, tipo, padrao=None, temp="keep", fim="keep"):
    """Atualiza a linha do tipo. padrao=None mantém o padrão; temp/fim='keep' mantêm;
    temp=None e fim=None limpam o limite temporário."""
    ws = obter_ou_criar_aba_limites(sh)
    dados = ws.get_all_values()
    linha = None
    for idx, row in enumerate(dados[1:], start=2):
        if row and row[0].strip().upper() == tipo:
            linha = idx
            break
    if linha is None:
        ws.append_row([tipo, "", "", ""], insert_data_option="INSERT_ROWS")
        linha = len(dados) + 1
    if padrao is not None:
        gravar_celula(ws, linha, 2, int(padrao))
    if temp != "keep":
        gravar_celula(ws, linha, 3, "" if temp is None else int(temp))
    if fim != "keep":
        gravar_celula(ws, linha, 4, "" if fim is None else fim.strftime("%d/%m/%Y"))
    obter_limites_servico.clear()

def limite_mensal_do_perfil():
    """Limite mensal de serviços válido AGORA para o perfil logado (perfil 2 = comentarista;
    os demais = leitor), conforme Menu ADM > Limites de Serviço."""
    tipo = "COMENTARISTA" if st.session_state.user_profile == "2" else "LEITOR"
    return limite_vigente(tipo)[0]

def limite_mensal_atingido(escala, nome_usuario, data_referencia):
    """O ADM (perfil 3) não tem limite mensal de serviços."""
    if st.session_state.user_profile == "3":
        return False
    return contar_servicos_no_mes(escala, nome_usuario, data_referencia) >= limite_mensal_do_perfil()

def valor_novena(row):
    """Valor normalizado da coluna NOVENA: '' (não é novena), 'SIM' (com comentarista) ou 'SIM-SC' (sem comentarista).
    Tolerante: maiúsculas/minúsculas, espaços, travessões diferentes ('–', '—'), 'SIM SC', 'SIM (sem comentarista)'."""
    bruto = row.get('NOVENA', None)
    if bruto is None:  # cabeçalho escrito diferente ('Novena', 'NOVENA ' etc.)
        for k, val in row.items():
            if str(k).strip().upper() == 'NOVENA':
                bruto = val
                break
    v = str(bruto if bruto is not None else '').strip().upper()
    if not v.startswith('SIM'):
        return ''
    resto = v[3:]
    if 'SC' in resto or 'SEM' in resto:
        return 'SIM-SC'
    return 'SIM'

def eh_novena(row):
    return valor_novena(row) in ('SIM', 'SIM-SC')

def novena_sem_comentarista(row):
    return valor_novena(row) == 'SIM-SC'

# Datas especiais (todo ano) em que só leitores do Grupo A podem se escalar, além das Solenidades:
# 24/12, 25/12, 31/12 e 01/01  ->  (dia, mês)
DATAS_ESPECIAIS_SO_GRUPO_A = {(24, 12), (25, 12), (31, 12), (1, 1)}

def eh_data_especial_so_grupo_a(dia_str):
    data_evento = extrair_data_evento(dia_str)
    return data_evento is not None and (data_evento.day, data_evento.month) in DATAS_ESPECIAIS_SO_GRUPO_A

def grupo_b_restrito(row):
    """Grupo B (leitores em formação) só pode se escalar de segunda a sexta, e nunca em Solenidades,
    Novenas ou nas datas especiais 24/12, 25/12, 31/12 e 01/01 (dias exclusivos do Grupo A).
    Grupo A não tem essa restrição."""
    if st.session_state.user_grupo != "B":
        return False
    dia = str(row.get('DIA', ''))
    solenidade = str(row.get('SOLENIDADE', 'NÃO')).strip().upper()
    if eh_fim_de_semana(dia):
        return True
    if solenidade == 'SIM' or eh_novena(row):
        return True
    if eh_data_especial_so_grupo_a(dia):
        return True
    return False

def extrair_data_evento(dia_str):
    match = re.search(r'(\d{2}/\d{2}/\d{4})', str(dia_str))
    if match:
        try:
            return datetime.strptime(match.group(1), "%d/%m/%Y").date()
        except:
            pass
    return None

def excluir_intencoes_antigas(sh):
    """Remove da aba 'Respostas' as linhas cuja missa (coluna 'Data') já ocorreu
    há pelo menos 1 dia. Roda de forma silenciosa; qualquer erro é ignorado,
    sem interromper o app."""
    try:
        ws_resp = sh.worksheet("Respostas")
        dados = ws_resp.get_all_values()
        if len(dados) < 2:
            return

        cabecalho = dados[0]
        colunas_resp = {nome.strip().upper(): idx for idx, nome in enumerate(cabecalho)}
        col_data = colunas_resp.get('DATA')
        if col_data is None:
            return

        hoje = date.today()
        linhas_para_excluir = []
        for idx, row in enumerate(dados[1:], start=2):
            if col_data >= len(row):
                continue
            data_missa = extrair_data_evento(row[col_data])
            if data_missa is None:
                continue
            if hoje > data_missa:  # pelo menos 1 dia já se passou desde a missa
                linhas_para_excluir.append(idx)

        # Exclui de baixo pra cima, pra não bagunçar os índices das linhas restantes
        for idx in sorted(linhas_para_excluir, reverse=True):
            ws_resp.delete_rows(idx)
    except Exception:
        pass

def processar_tentativa_cancelamento(sh, nome_usuario, dia_evento):
    data_evento = extrair_data_evento(dia_evento)
    if data_evento:
        hoje = date.today()
        vespera = data_evento - timedelta(days=1)
        if hoje >= vespera:
            st.error("Contate o coordenador para a sua substituição")
            try:
                ws_leitores = sh.worksheet("Nomes dos Leitores")
                leitores_rows = ws_leitores.get_all_values()
                colunas_leit = obter_colunas_leitores()
                col_nome = colunas_leit.get('NOME', 1) - 1
                col_faltas = colunas_leit.get('CONTADOR DE FALTAS')
                for r_idx, l_row in enumerate(leitores_rows[1:], start=2):
                    if len(l_row) > col_nome and l_row[col_nome].strip().upper() == nome_usuario.strip().upper():
                        if col_faltas:
                            faltas_atual = l_row[col_faltas - 1].strip() if len(l_row) >= col_faltas and l_row[col_faltas - 1].strip().isdigit() else "0"
                            novo_faltas = int(faltas_atual) + 1
                            gravar_celula(ws_leitores, r_idx, col_faltas, str(novo_faltas))
                        break
            except Exception:
                pass
            return False
    return True

def eh_fim_de_semana(dia_str):
    d = dia_str.lower()
    return "sábado" in d or "sabado" in d or "domingo" in d

def eh_dia_4(dia_str):
    d = extrair_data_evento(dia_str)
    return d is not None and d.day == 4

def deve_exibir_comentarista(row):
    """Comentarista abre em fins de semana, solenidades, todo dia 4 do mês e em dias com NOVENA = SIM (mesmo em dia de semana). NOVENA = SIM-SC (sem comentarista) não abre o comentarista por conta da novena."""
    dia = str(row.get('DIA', ''))
    solenidade = str(row.get('SOLENIDADE', 'NÃO')).strip().upper()
    # Novena abre o comentarista, exceto a variante SIM-SC (sem comentarista).
    novena_abre = eh_novena(row) and not novena_sem_comentarista(row)
    return eh_fim_de_semana(dia) or solenidade == 'SIM' or eh_dia_4(dia) or novena_abre

def deve_exibir_leitura2(row):
    """2ª Leitura abre só em fins de semana e solenidades (dia 4 e NOVENA em dia de semana NÃO abrem a 2ª Leitura)."""
    dia = str(row.get('DIA', ''))
    solenidade = str(row.get('SOLENIDADE', 'NÃO')).strip().upper()
    return eh_fim_de_semana(dia) or solenidade == 'SIM'

def evento_e_hoje_ou_futuro(row):
    data_evento = extrair_data_evento(str(row.get('DIA', '')))
    if data_evento is None:
        return True  # não foi possível identificar a data no texto; mantém o evento por segurança
    return data_evento >= date.today()


# --- RENDERIZAÇÃO DO CABEÇALHO OFICIAL IMUTÁVEL ---
st.markdown("""
    <div class="cartao-superior-oficial">
        <img class="imagem-layout-completo" src="https://i.ibb.co/j92LZnZJ/novo-logo-oficial.png" />
    </div>
""", unsafe_allow_html=True)


# --- TELA DE LOGIN ---
if not st.session_state.logged_in:
    st.markdown('<div class="titulo-identificacao">Identificação do Leitor</div>', unsafe_allow_html=True)
    with st.form("login_form"):
        input_nome = st.text_input("Nome cadastrado:")
        input_senha = st.text_input("ID (Senha):", type="password")
        submit_login = st.form_submit_button("Entrar")
        
        if submit_login:
            try:
                sh = get_connection()
                ws_leitores = sh.worksheet("Nomes dos Leitores")
                leitores_data = ws_leitores.get_all_values()
                colunas_leit = obter_colunas_leitores()
                col_nome = colunas_leit.get('NOME', 1) - 1
                col_id = colunas_leit.get('ID', 2) - 1
                col_perfil = colunas_leit.get('PERFIL')
                col_grupo = colunas_leit.get('GRUPO')
                
                usuario_encontrado = False
                usuario_bloqueado = False
                for idx, row in enumerate(leitores_data[1:], start=2):
                    if len(row) > col_id and row[col_nome].strip().upper() == input_nome.strip().upper() and row[col_id].strip() == input_senha.strip():
                        if row[col_id].strip() in obter_bloqueados():
                            usuario_bloqueado = True
                            break
                        st.session_state.logged_in = True
                        st.session_state.user_name = row[col_nome].strip()
                        st.session_state.user_id = row[col_id].strip()
                        st.session_state.user_profile = row[col_perfil - 1].strip() if col_perfil and len(row) >= col_perfil else ""
                        st.session_state.user_grupo = row[col_grupo - 1].strip().upper() if col_grupo and len(row) >= col_grupo else ""
                        usuario_encontrado = True
                        break
                
                if usuario_encontrado:
                    excluir_intencoes_antigas(sh)
                    st.rerun()
                elif usuario_bloqueado:
                    st.error("Este usuário está bloqueado. Procure o administrador.")
                else:
                    st.error("Nome ou ID inválidos. Verifique seus dados.")
            except Exception as e:
                st.error(f"Erro ao conectar com a base de dados: {e}")
    st.stop()


# --- ÁREA LOGADA INTERNA ---
perfil_texto = "LEITOR"
if st.session_state.user_profile == "2":
    perfil_texto = "LEITOR & COMENTARISTA"
elif st.session_state.user_profile == "3":
    perfil_texto = "ADM"
elif st.session_state.user_profile == "5":
    perfil_texto = "ACOLHIDA"

# Secretaria (ID 98): reconhecida pelo ID/perfil; tem "Ver Intenções", mas NÃO tem "Intenções em Lote"
# (o lançamento em lote é exclusivo do ADM).
eh_secretaria = usuario_e_secretaria(st.session_state.user_profile, st.session_state.get("user_id", ""))
pode_lote_intencoes = (st.session_state.user_profile == "3")
if eh_secretaria and st.session_state.user_profile != "3":
    perfil_texto = "SECRETARIA"

# 1. Barra Terracota (identificação do Servo(a))
st.markdown(f"""
    <div class="barra-status-alinhada">
        <div class="texto-logado-interno">Servo(a): {st.session_state.user_name} ({perfil_texto})</div>
    </div>
""", unsafe_allow_html=True)

# 2. Instrução, logo abaixo da identificação do Servo(a), só na tela inicial
if st.session_state.pagina == "home":
    st.markdown('<div style="background-color: #A9ACB4; color: #10141A; border-radius: 8px; padding: 16px; text-align: center; font-size: 16px; font-weight: 600; margin-top: 10px; margin-bottom: 10px; font-family: sans-serif;">Selecione uma opção no menu abaixo para começar.</div>', unsafe_allow_html=True)

# 3. Menu de Botões Nativo, em coluna única (container com key="menu_grid" gera a classe .st-key-menu_grid usada no CSS acima)
# O botão "Sair" fica por último, dentro do próprio menu.
# Para o ADM (perfil 3), "Coletar Intenções", "Ver Intenções", "Intenções em Lote" e
# "Lotes de Intenções" ficam dentro do "Menu ADM" (tela gestao_usuarios), não no menu principal.
# A Secretaria não tem acesso ao Menu ADM, então mantém "Ver Intenções" no menu principal.
# Perfil "5" tem menu restrito: só "Ver Intenções" (Secretaria) e "Sair".
pode_coletar_intencoes = (st.session_state.user_profile == "3")
pode_ver_intencoes = pode_coletar_intencoes or eh_secretaria
ver_intencoes_no_menu_principal = eh_secretaria and not pode_coletar_intencoes
with st.container(key="menu_grid"):
    if st.session_state.user_profile == "5":
        if ver_intencoes_no_menu_principal:
            st.button("Ver Intenções", key="menu_intencoes", on_click=navegar_para, args=("ver_intencoes",), use_container_width=True)
    else:
        st.button("Orientações para os leitores", key="menu_orientacoes", on_click=navegar_para, args=("orientacoes",), use_container_width=True)
        st.button("Escala Geral", key="menu_geral", on_click=navegar_para, args=("escala_geral",), use_container_width=True)
        st.button("Minha Escala", key="menu_minha", on_click=navegar_para, args=("minha_escala",), use_container_width=True)
        st.button("Exibir Escala (PDF)", key="menu_pdf", on_click=navegar_para, args=("exibir_escala",), use_container_width=True)
        st.button("Aguardando Leitores", key="menu_vagas", on_click=navegar_para, args=("aguardando",), use_container_width=True)
        if ver_intencoes_no_menu_principal:
            st.button("Ver Intenções", key="menu_intencoes", on_click=navegar_para, args=("ver_intencoes",), use_container_width=True)
        st.link_button("Liturgia Diária", "https://liturgia.cancaonova.com/pb/", use_container_width=True)
        if st.session_state.user_profile == "3":
            st.button("Roteiro", key="menu_roteiro", on_click=navegar_para, args=("cadastrar_roteiro",), use_container_width=True)
            st.button("Menu ADM", key="menu_gestao_usuarios", on_click=navegar_para, args=("gestao_usuarios",), use_container_width=True)
    st.button("🚪 Sair", key="btn_logout_definitivo", on_click=efetuar_logout, use_container_width=True)

# Proteção extra: se por algum motivo o perfil 5 (Acolhida) estiver numa página que não é permitida
# para ele (ex: sessão antiga), volta para o menu principal.
paginas_permitidas_perfil5 = (("home",)
                              + (("ver_intencoes",) if pode_ver_intencoes else ())
                              + (("intencoes_lote",) if pode_lote_intencoes else ()))
if st.session_state.user_profile == "5" and st.session_state.pagina not in paginas_permitidas_perfil5:
    st.session_state.pagina = "home"
# Sessão antiga numa tela sem permissão: Coletar Intenções só ADM; Ver Intenções só ADM e Secretaria.
if not pode_coletar_intencoes and st.session_state.pagina == "coletar_intencoes":
    st.session_state.pagina = "home"
if not pode_ver_intencoes and st.session_state.pagina == "ver_intencoes":
    st.session_state.pagina = "home"


# Carregamento seguro dos dados da escala para os blocos abaixo
escala_data = carregar_dados_escala()
colunas_escala = obter_colunas_escala()
roteiros_data = obter_roteiros()
penalidades_data = obter_penalidades()
suspensoes_data = obter_suspensoes()
bloqueados_data = obter_bloqueados()
datas_travadas_data = obter_datas_travadas()
is_adm = (st.session_state.user_profile == "3")
lista_todos_leitores = obter_lista_leitores() if is_adm else []


# --- FUNÇÃO CENTRAL DE RENDERIZAÇÃO DOS EVENTOS ---
OPCAO_NOME_MANUAL = "(Digitar nome manualmente)"

def renderizar_evento(idx, row, modo_aguardando=False):
    dia = str(row.get('DIA', ''))
    horario = str(row.get('HORARIO', ''))
    solenidade = str(row.get('SOLENIDADE', 'NÃO')).strip().upper()
    data_evento_atual = extrair_data_evento(dia)
    travado_motivo = dia_esta_travado(data_evento_atual, datas_travadas_data)

    comentarista = str(row.get('COMENTARISTA', '')).strip()
    leitura1 = str(row.get('LEITURA1', '')).strip()
    leitura2 = str(row.get('LEITURA2', '')).strip()
    
    mostrar_comentarista = deve_exibir_comentarista(row)
    mostrar_l2 = deve_exibir_leitura2(row)
    
    tem_vago = (not leitura1) or (mostrar_comentarista and not comentarista) or (mostrar_l2 and not leitura2)
    if modo_aguardando and not tem_vago:
        return

    header_text = f"📅 **{dia}** — ⏰ **{horario}**"
    if solenidade == 'SIM':
        header_text += " ✨ *(Solenidade)*"
    if eh_dia_4(dia):
        header_text += " *(Missa da Saúde)*"
    if eh_novena(row):
        header_text += " 🕯️ *(Novena)*"
    st.markdown(header_text)

    if eh_dia_4(dia):
        st.markdown(
            '<img src="https://i.ibb.co/5XT3ZnxX/Whats-App-Image-2026-07-23-at-09-57-56.jpg" '
            'style="height:31px; width:auto; vertical-align:middle; margin:-8px 0 4px 0;">',
            unsafe_allow_html=True
        )

    data_evento = extrair_data_evento(dia)
    if data_evento:
        data_evento_fmt = data_evento.strftime("%d/%m/%Y")
        chave_roteiro = (data_evento_fmt, normalizar_horario(horario))
        if chave_roteiro in roteiros_data:
            st.markdown(f"📄 [Roteiro dessa missa]({roteiros_data[chave_roteiro]})")

    if travado_motivo is not None and not is_adm:
        aviso_trava = "🔒 Escala travada pela coordenação para este dia."
        if travado_motivo:
            aviso_trava += f" Motivo: {travado_motivo}"
        st.warning(aviso_trava)

    usuario_atual = st.session_state.user_name

    if f"alterando_com_{idx}" not in st.session_state:
        st.session_state[f"alterando_com_{idx}"] = False
    if f"alterando_l1_{idx}" not in st.session_state:
        st.session_state[f"alterando_l1_{idx}"] = False
    if f"alterando_l2_{idx}" not in st.session_state:
        st.session_state[f"alterando_l2_{idx}"] = False

    # 1. COMENTARISTA
    if mostrar_comentarista:
        val_com = comentarista if comentarista else "Vago"
        c_col1, c_col2 = st.columns([3, 1.5])
        c_col1.write(f"**COMENTARISTA:** {val_com}")
        
        if is_adm:
            if not st.session_state[f"alterando_com_{idx}"]:
                if c_col2.button("Alterar", key=f"btn_alt_com_{idx}"):
                    st.session_state[f"alterando_com_{idx}"] = True
                    st.rerun()
            else:
                novo_nome_com = c_col2.selectbox("Novo Leitor:", ["(Vago)", OPCAO_NOME_MANUAL] + lista_todos_leitores, key=f"sel_com_{idx}")
                nome_manual_com = ""
                if novo_nome_com == OPCAO_NOME_MANUAL:
                    nome_manual_com = c_col2.text_input("Nome:", key=f"txt_com_{idx}")
                if c_col2.button("Salvar", key=f"save_com_{idx}"):
                    if novo_nome_com == "(Vago)":
                        val_salvar = ""
                    elif novo_nome_com == OPCAO_NOME_MANUAL:
                        val_salvar = nome_manual_com.strip()
                    else:
                        val_salvar = novo_nome_com
                    if novo_nome_com == OPCAO_NOME_MANUAL and not val_salvar:
                        c_col2.error("Digite um nome.")
                    else:
                        sh_conn = get_connection()
                        ws_live = sh_conn.worksheet("Escala")
                        gravar_celula(ws_live, idx + 2, colunas_escala['COMENTARISTA'], val_salvar)
                        carregar_dados_escala.clear()
                        st.session_state[f"alterando_com_{idx}"] = False
                        st.success("Alterado com sucesso!")
                        time.sleep(2.5)
                        st.rerun()
        else:
            if not comentarista:
                if travado_motivo is not None:
                    c_col2.caption("🔒 Travado")
                elif c_col2.button("Servir", key=f"s_com_{idx}"):
                    info_suspensao = leitor_esta_suspenso(usuario_atual, suspensoes_data)
                    if info_suspensao:
                        msg_susp = f"Você está suspenso(a) até {info_suspensao['data_fim'].strftime('%d/%m/%Y')} e não pode se escalar."
                        if info_suspensao["motivo"]:
                            msg_susp += f" Motivo: {info_suspensao['motivo']}"
                        st.error(msg_susp)
                    elif st.session_state.user_profile == "1":
                        st.error("Você não possui o perfil “Comentarista”")
                    elif limite_mensal_atingido(escala_data, usuario_atual, data_evento_atual):
                        st.error(f"Você já atingiu o limite de {limite_mensal_do_perfil()} serviços neste mês")
                    elif usuario_ja_escalado_no_dia(escala_data, dia, usuario_atual):
                        st.error("Você já possui uma função agendada neste dia.")
                    else:
                        sh_conn = get_connection()
                        ws_live = sh_conn.worksheet("Escala")
                        gravar_celula(ws_live, idx + 2, colunas_escala['COMENTARISTA'], usuario_atual)
                        carregar_dados_escala.clear()
                        mensagem_penalidade = consumir_penalidade(sh_conn, usuario_atual)
                        st.success("Escalado como Comentarista!")
                        if mensagem_penalidade:
                            st.warning(mensagem_penalidade)
                        time.sleep(2.5)
                        st.rerun()
            else:
                if comentarista.upper() == usuario_atual.upper():
                    if c_col2.button("Cancelar", key=f"c_com_{idx}"):
                        sh_conn = get_connection()
                        if processar_tentativa_cancelamento(sh_conn, usuario_atual, dia):
                            ws_live = sh_conn.worksheet("Escala")
                            gravar_celula(ws_live, idx + 2, colunas_escala['COMENTARISTA'], "")
                            carregar_dados_escala.clear()
                            st.success("Cancelado com sucesso!")
                            time.sleep(2.5)
                            st.rerun()

    # 2. 1ª LEITURA
    val_l1 = leitura1 if leitura1 else "Vago"
    l1_col1, l1_col2 = st.columns([3, 1.5])
    l1_col1.write(f"**1ª LEITURA:** {val_l1}")

    if is_adm:
        if not st.session_state[f"alterando_l1_{idx}"]:
            if l1_col2.button("Alterar", key=f"btn_alt_l1_{idx}"):
                st.session_state[f"alterando_l1_{idx}"] = True
                st.rerun()
        else:
            novo_nome_l1 = l1_col2.selectbox("Novo Leitor:", ["(Vago)", OPCAO_NOME_MANUAL] + lista_todos_leitores, key=f"sel_l1_{idx}")
            nome_manual_l1 = ""
            if novo_nome_l1 == OPCAO_NOME_MANUAL:
                nome_manual_l1 = l1_col2.text_input("Nome:", key=f"txt_l1_{idx}")
            if l1_col2.button("Salvar", key=f"save_l1_{idx}"):
                if novo_nome_l1 == "(Vago)":
                    val_salvar = ""
                elif novo_nome_l1 == OPCAO_NOME_MANUAL:
                    val_salvar = nome_manual_l1.strip()
                else:
                    val_salvar = novo_nome_l1
                if novo_nome_l1 == OPCAO_NOME_MANUAL and not val_salvar:
                    l1_col2.error("Digite um nome.")
                else:
                    sh_conn = get_connection()
                    ws_live = sh_conn.worksheet("Escala")
                    gravar_celula(ws_live, idx + 2, colunas_escala['LEITURA1'], val_salvar)
                    carregar_dados_escala.clear()
                    st.session_state[f"alterando_l1_{idx}"] = False
                    st.success("Alterado com sucesso!")
                    time.sleep(2.5)
                    st.rerun()
    else:
        if not leitura1:
            if travado_motivo is not None:
                l1_col2.caption("🔒 Travado")
            elif l1_col2.button("Servir", key=f"s_l1_{idx}"):
                info_suspensao = leitor_esta_suspenso(usuario_atual, suspensoes_data)
                if info_suspensao:
                    msg_susp = f"Você está suspenso(a) até {info_suspensao['data_fim'].strftime('%d/%m/%Y')} e não pode se escalar."
                    if info_suspensao["motivo"]:
                        msg_susp += f" Motivo: {info_suspensao['motivo']}"
                    st.error(msg_susp)
                elif grupo_b_restrito(row):
                    st.error("Este dia é exclusivo do Grupo A (fins de semana, Solenidades, Novenas, 24/12, 25/12, 31/12 e 01/01). Leitores do Grupo B só podem se escalar nos demais dias de semana.")
                elif limite_mensal_atingido(escala_data, usuario_atual, data_evento_atual):
                    st.error(f"Você já atingiu o limite de {limite_mensal_do_perfil()} serviços neste mês")
                elif usuario_ja_escalado_no_dia(escala_data, dia, usuario_atual):
                    st.error("Você já possui uma função agendada neste dia.")
                else:
                    sh_conn = get_connection()
                    ws_live = sh_conn.worksheet("Escala")
                    gravar_celula(ws_live, idx + 2, colunas_escala['LEITURA1'], usuario_atual)
                    carregar_dados_escala.clear()
                    mensagem_penalidade = consumir_penalidade(sh_conn, usuario_atual)
                    st.success("Escalado na 1ª Leitura!")
                    if mensagem_penalidade:
                        st.warning(mensagem_penalidade)
                    time.sleep(2.5)
                    st.rerun()
        else:
            if leitura1.upper() == usuario_atual.upper():
                if l1_col2.button("Cancelar", key=f"c_l1_{idx}"):
                    sh_conn = get_connection()
                    if processar_tentativa_cancelamento(sh_conn, usuario_atual, dia):
                        ws_live = sh_conn.worksheet("Escala")
                        gravar_celula(ws_live, idx + 2, colunas_escala['LEITURA1'], "")
                        carregar_dados_escala.clear()
                        st.success("Cancelado com sucesso!")
                        time.sleep(2.5)
                        st.rerun()

    # 3. 2ª LEITURA
    if mostrar_l2:
        val_l2 = leitura2 if leitura2 else "Vago"
        l2_col1, l2_col2 = st.columns([3, 1.5])
        l2_col1.write(f"**2ª LEITURA:** {val_l2}")

        if is_adm:
            if not st.session_state[f"alterando_l2_{idx}"]:
                if l2_col2.button("Alterar", key=f"btn_alt_l2_{idx}"):
                    st.session_state[f"alterando_l2_{idx}"] = True
                    st.rerun()
            else:
                novo_nome_l2 = l2_col2.selectbox("Novo Leitor:", ["(Vago)", OPCAO_NOME_MANUAL] + lista_todos_leitores, key=f"sel_l2_{idx}")
                nome_manual_l2 = ""
                if novo_nome_l2 == OPCAO_NOME_MANUAL:
                    nome_manual_l2 = l2_col2.text_input("Nome:", key=f"txt_l2_{idx}")
                if l2_col2.button("Salvar", key=f"save_l2_{idx}"):
                    if novo_nome_l2 == "(Vago)":
                        val_salvar = ""
                    elif novo_nome_l2 == OPCAO_NOME_MANUAL:
                        val_salvar = nome_manual_l2.strip()
                    else:
                        val_salvar = novo_nome_l2
                    if novo_nome_l2 == OPCAO_NOME_MANUAL and not val_salvar:
                        l2_col2.error("Digite um nome.")
                    else:
                        sh_conn = get_connection()
                        ws_live = sh_conn.worksheet("Escala")
                        gravar_celula(ws_live, idx + 2, colunas_escala['LEITURA2'], val_salvar)
                        carregar_dados_escala.clear()
                        st.session_state[f"alterando_l2_{idx}"] = False
                        st.success("Alterado com sucesso!")
                        time.sleep(2.5)
                        st.rerun()
        else:
            if not leitura2:
                if travado_motivo is not None:
                    l2_col2.caption("🔒 Travado")
                elif l2_col2.button("Servir", key=f"s_l2_{idx}"):
                    info_suspensao = leitor_esta_suspenso(usuario_atual, suspensoes_data)
                    if info_suspensao:
                        msg_susp = f"Você está suspenso(a) até {info_suspensao['data_fim'].strftime('%d/%m/%Y')} e não pode se escalar."
                        if info_suspensao["motivo"]:
                            msg_susp += f" Motivo: {info_suspensao['motivo']}"
                        st.error(msg_susp)
                    elif grupo_b_restrito(row):
                        st.error("Este dia é exclusivo do Grupo A (fins de semana, Solenidades, Novenas, 24/12, 25/12, 31/12 e 01/01). Leitores do Grupo B só podem se escalar nos demais dias de semana.")
                    elif limite_mensal_atingido(escala_data, usuario_atual, data_evento_atual):
                        st.error(f"Você já atingiu o limite de {limite_mensal_do_perfil()} serviços neste mês")
                    elif usuario_ja_escalado_no_dia(escala_data, dia, usuario_atual):
                        st.error("Você já possui uma função agendada neste dia.")
                    else:
                        sh_conn = get_connection()
                        ws_live = sh_conn.worksheet("Escala")
                        gravar_celula(ws_live, idx + 2, colunas_escala['LEITURA2'], usuario_atual)
                        carregar_dados_escala.clear()
                        mensagem_penalidade = consumir_penalidade(sh_conn, usuario_atual)
                        st.success("Escalado na 2ª Leitura!")
                        if mensagem_penalidade:
                            st.warning(mensagem_penalidade)
                        time.sleep(2.5)
                        st.rerun()
            else:
                if leitura2.upper() == usuario_atual.upper():
                    if l2_col2.button("Cancelar", key=f"c_l2_{idx}"):
                        sh_conn = get_connection()
                        if processar_tentativa_cancelamento(sh_conn, usuario_atual, dia):
                            ws_live = sh_conn.worksheet("Escala")
                            gravar_celula(ws_live, idx + 2, colunas_escala['LEITURA2'], "")
                            carregar_dados_escala.clear()
                            st.success("Cancelado com sucesso!")
                            time.sleep(2.5)
                            st.rerun()

    st.markdown("---")

# --- ROTEAMENTO E CONTEÚDOS ---
pagina_mudou = (st.session_state.pagina != st.session_state.ultima_pagina_rolada)

if st.session_state.pagina != "home":
    st.button("⬅️ Voltar ao Menu Principal", key="btn_voltar_menu", on_click=navegar_para, args=("home",))
    st.markdown('<div id="ancora-conteudo"></div>', unsafe_allow_html=True)

    # Rola automaticamente até o início do conteúdo desta tela - SÓ quando a página muda de verdade
    # (evita perder a posição de rolagem quando o ADM clica em Alterar/Salvar na mesma tela)
    if pagina_mudou:
        _nonce_scroll = f"{st.session_state.pagina}-{time.time()}"
        components.html(f"""
            <!-- nonce:{_nonce_scroll} -->
            <script>
                setTimeout(function() {{
                    try {{
                        var doc = window.parent.document;
                        var el = doc.getElementById("ancora-conteudo");
                        if (!el) {{ return; }}
                        var contentEl = el;
                        var scrollable = null;
                        while (contentEl && contentEl !== doc.body) {{
                            var style = doc.defaultView.getComputedStyle(contentEl);
                            if ((style.overflowY === "auto" || style.overflowY === "scroll") && contentEl.scrollHeight > contentEl.clientHeight) {{
                                scrollable = contentEl;
                                break;
                            }}
                            contentEl = contentEl.parentElement;
                        }}
                        if (scrollable) {{
                            var elRect = el.getBoundingClientRect();
                            var scrollableRect = scrollable.getBoundingClientRect();
                            var alvo = scrollable.scrollTop + (elRect.top - scrollableRect.top);
                            scrollable.scrollTop = alvo;
                        }} else {{
                            el.scrollIntoView({{behavior: "auto", block: "start"}});
                        }}
                    }} catch (e) {{
                        console.log("[SCROLL-DEBUG] ERRO:", e);
                    }}
                }}, 20);
            </script>
        """, height=0)
        st.session_state.ultima_pagina_rolada = st.session_state.pagina
else:
    # De volta ao menu principal: rola instantaneamente para o topo da página - só na primeira vez que chega no home
    if pagina_mudou:
        _nonce_topo = f"home-{time.time()}"
        components.html(f"""
            <!-- nonce:{_nonce_topo} -->
            <script>
                setTimeout(function() {{
                    try {{
                        var doc = window.parent.document;
                        var candidatos = doc.querySelectorAll('section, div, main');
                        candidatos.forEach(function(el) {{
                            var style = doc.defaultView.getComputedStyle(el);
                            if ((style.overflowY === "auto" || style.overflowY === "scroll") && el.scrollHeight > el.clientHeight) {{
                                el.scrollTop = 0;
                            }}
                        }});
                        doc.documentElement.scrollTop = 0;
                        doc.body.scrollTop = 0;
                        window.parent.scrollTo(0, 0);
                    }} catch (e) {{
                        console.log("[SCROLL-DEBUG] ERRO ao rolar para o topo:", e);
                    }}
                }}, 20);
            </script>
        """, height=0)
        st.session_state.ultima_pagina_rolada = "home"

if st.session_state.pagina == "home":
    pass

elif st.session_state.pagina == "cadastrar_roteiro":
    st.subheader("Cadastrar Roteiro")
    if st.session_state.user_profile != "3":
        st.error("Apenas o ADM pode acessar esta tela.")
    else:
        st.write("Selecione a data da missa.")
        data_roteiro = st.date_input("Data da missa:", format="DD/MM/YYYY", key="data_roteiro_input")

        horarios_padrao_data = obter_horarios_padrao()
        opcoes_horario = horarios_disponiveis_para_data(data_roteiro, escala_data, horarios_padrao_data)

        if not opcoes_horario:
            st.warning("Não há horário de missa cadastrado para essa data (nem na tabela de horários padrão, nem na Escala Geral). Cadastre o horário na aba 'Horarios_Padrao' ou na 'Escala' antes de continuar.")
        else:
            with st.container(key="destaque_horario_roteiro"):
                horario_roteiro = st.selectbox("Horário da missa:", opcoes_horario, index=None, placeholder="Selecione o horário...", key="horario_roteiro_select")
            link_roteiro = st.text_input("Link do arquivo de roteiro:")

            if st.button("Salvar Roteiro"):
                if not horario_roteiro:
                    st.error("Selecione o horário da missa.")
                elif not link_roteiro.strip():
                    st.error("Informe o link do arquivo de roteiro.")
                else:
                    sh_conn = get_connection()
                    data_str = data_roteiro.strftime("%d/%m/%Y")
                    salvar_roteiro(sh_conn, data_str, horario_roteiro, link_roteiro.strip())
                    obter_roteiros.clear()
                    st.success(f"Roteiro salvo para {data_str} às {horario_roteiro}!")
                    time.sleep(2.5)
                    st.rerun()

        st.markdown("---")
        st.write("**Roteiros já cadastrados:**")
        if not roteiros_data:
            st.info("Nenhum roteiro cadastrado ainda.")
        else:
            for (data_str, horario_str), link in sorted(roteiros_data.items()):
                col_link, col_excluir = st.columns([4, 1])
                col_link.markdown(f"- **{data_str} às {horario_str}**: [{link}]({link})")
                if col_excluir.button("🗑️ Excluir", key=f"excluir_roteiro_{data_str}_{horario_str}"):
                    sh_conn = get_connection()
                    if excluir_roteiro(sh_conn, data_str, horario_str):
                        obter_roteiros.clear()
                        st.success(f"Roteiro de {data_str} às {horario_str} removido!")
                        time.sleep(2.5)
                        st.rerun()
                    else:
                        st.error("Não foi possível encontrar esse roteiro para remover.")

elif st.session_state.pagina == "gestao_usuarios":
    st.subheader("Menu ADM")
    if st.session_state.user_profile != "3":
        st.error("Apenas o ADM pode acessar esta tela.")
    else:
        # Atalhos para as telas de intenções (antes ficavam no menu principal).
        st.markdown("**Intenções**")
        with st.container(key="menu_adm_intencoes"):
            col_adm_1, col_adm_2 = st.columns(2)
            col_adm_1.button("Coletar Intenções", key="adm_coletar_intencoes", on_click=navegar_para, args=("coletar_intencoes",), use_container_width=True)
            col_adm_2.button("Ver Intenções", key="adm_ver_intencoes", on_click=navegar_para, args=("ver_intencoes",), use_container_width=True)
            col_adm_1.button("Intenções em Lote", key="adm_intencoes_lote", on_click=navegar_para, args=("intencoes_lote",), use_container_width=True)
            col_adm_2.button("Lotes de Intenções", key="adm_lotes_intencoes", on_click=navegar_para, args=("lotes_intencoes",), use_container_width=True)
        st.markdown("---")
        st.markdown("**Inserir Manuais**")  # materiais extras; o texto principal das orientações fica no arquivo orientacoes.html
        with st.expander("Outros materiais (PDF ou link), além das orientações", expanded=False):
            # Limpeza dos campos feita ANTES de criar os widgets (limitação do Streamlit).
            if st.session_state.pop("manual_limpar", False):
                st.session_state["manual_novo_titulo"] = ""
                st.session_state["manual_novo_link"] = ""
            st.caption("Informe o título e o link: de um PDF no Google Drive (Compartilhar > \"Qualquer pessoa com o link\" > Copiar link) ou de uma página de orientações. Não use link de pasta. "
                       "Ele aparecerá para todos no botão \"Orientações para os leitores\".")
            st.text_input("Título:", key="manual_novo_titulo")
            st.text_input("Link do PDF:", key="manual_novo_link")
            if st.button("💾 Salvar manual", key="btn_salvar_manual", use_container_width=True):
                try:
                    salvar_manual(get_connection(), st.session_state.get("manual_novo_titulo", ""),
                                  st.session_state.get("manual_novo_link", ""), st.session_state.user_name)
                    obter_manuais.clear()
                    st.session_state["manual_limpar"] = True
                    st.success("Manual salvo!")
                    time.sleep(2.0)
                    st.rerun()
                except ValueError as erro_validacao:
                    st.warning(str(erro_validacao))
                except Exception as erro_manual:
                    st.error(f"Não foi possível salvar o manual: {erro_manual}")

            st.markdown("---")
            st.write("**Manuais já cadastrados:**")
            manuais_adm = obter_manuais()
            if not manuais_adm:
                st.info("Nenhum manual cadastrado ainda.")
            for manual in manuais_adm:
                col_link_m, col_excluir_m = st.columns([4, 1])
                col_link_m.markdown(f"- **{manual['TITULO']}**: [{manual['LINK']}]({manual['LINK']})")
                if col_excluir_m.button("🗑️ Excluir", key=f"manual_excluir_{manual['ID']}"):
                    try:
                        if excluir_manual(get_connection(), manual["ID"]):
                            obter_manuais.clear()
                            st.success("Manual excluído.")
                            time.sleep(2.0)
                            st.rerun()
                        else:
                            st.error("Manual não encontrado.")
                    except Exception as erro_manual:
                        st.error(f"Não foi possível excluir: {erro_manual}")
        st.markdown("---")
        st.markdown("**Gestão de Usuários**")
        aba_bloqueio, aba_mensagem, aba_suspensao, aba_sem_escala, aba_trava, aba_limites = st.tabs(["Bloquear/Desbloquear", "Inserir Mensagem", "Suspensão de Leitor", "Quem Não Serviu", "Trava de Escala", "Limites de Serviço"])

        with aba_bloqueio:
            st.write("Bloqueie ou desbloqueie o acesso de um usuário pelo ID (Senha). Um usuário bloqueado não consegue fazer login.")
            id_gestao = st.text_input("ID do usuário:", key="id_gestao_usuario")

            col_bloq, col_desbloq = st.columns(2)
            with col_bloq:
                if st.button("🔒 Bloquear", key="btn_bloquear_usuario", use_container_width=True):
                    if not id_gestao.strip():
                        st.error("Informe o ID do usuário.")
                    else:
                        sh_conn = get_connection()
                        bloquear_usuario(sh_conn, id_gestao.strip())
                        obter_bloqueados.clear()
                        st.success(f"ID {id_gestao.strip()} bloqueado!")
                        time.sleep(2.5)
                        st.rerun()
            with col_desbloq:
                if st.button("🔓 Desbloquear", key="btn_desbloquear_usuario", use_container_width=True):
                    if not id_gestao.strip():
                        st.error("Informe o ID do usuário.")
                    else:
                        sh_conn = get_connection()
                        if desbloquear_usuario(sh_conn, id_gestao.strip()):
                            obter_bloqueados.clear()
                            st.success(f"ID {id_gestao.strip()} desbloqueado!")
                            time.sleep(2.5)
                            st.rerun()
                        else:
                            st.error("Esse ID não estava bloqueado.")

            st.markdown("---")
            st.write("**IDs atualmente bloqueados:**")
            if not bloqueados_data:
                st.info("Nenhum usuário bloqueado no momento.")
            else:
                for id_bloqueado in sorted(bloqueados_data):
                    st.markdown(f"- {id_bloqueado}")

        with aba_mensagem:
            st.write("Selecione o leitor que teve uma falta. Na próxima vez que ele(a) se escalar, receberá o aviso de que a próxima falta sem avisar resultará em suspensão de 30 dias.")

            if not lista_todos_leitores:
                st.info("Nenhum leitor cadastrado encontrado.")
            else:
                leitor_penalidade = st.selectbox("Selecione o Leitor:", lista_todos_leitores, key="sel_penalidade")

                if st.button("Registrar Penalidade", key="btn_registrar_penalidade"):
                    sh_conn = get_connection()
                    registrar_penalidade(sh_conn, leitor_penalidade)
                    obter_penalidades.clear()
                    st.success(f"Penalidade registrada para {leitor_penalidade}.")
                    time.sleep(2.5)
                    st.rerun()

                st.markdown("---")
                st.write("**Penalidades pendentes (ainda não exibidas ao leitor):**")
                if not penalidades_data:
                    st.info("Nenhuma penalidade pendente no momento.")
                else:
                    for leitor_nome in sorted(penalidades_data.keys()):
                        st.markdown(f"- **{leitor_nome}**")

        with aba_suspensao:
            st.write("Selecione o leitor a ser suspenso. A suspensão dura 30 dias corridos, contados a partir de hoje.")

            if not lista_todos_leitores:
                st.info("Nenhum leitor cadastrado encontrado.")
            else:
                leitor_suspender = st.selectbox("Selecione o Leitor:", lista_todos_leitores, key="sel_suspender")
                motivo_suspensao = st.text_area("Motivo da suspensão (será exibido ao leitor):", key="motivo_suspender", placeholder="Ex: Ausências recorrentes sem aviso prévio nos últimos meses.")

                if st.button("Suspender por 30 dias", key="btn_suspender_leitor"):
                    sh_conn = get_connection()
                    registrar_suspensao(sh_conn, leitor_suspender, motivo_suspensao.strip())
                    obter_suspensoes.clear()
                    data_fim_prevista = date.today() + timedelta(days=30)
                    st.success(f"{leitor_suspender} suspenso(a) até {data_fim_prevista.strftime('%d/%m/%Y')}.")
                    time.sleep(2.5)
                    st.rerun()

                st.markdown("---")
                st.write("**Leitores atualmente suspensos:**")
                suspensos_ativos = {nome: info for nome, info in suspensoes_data.items() if info["data_fim"] >= date.today()}
                if not suspensos_ativos:
                    st.info("Nenhum leitor suspenso no momento.")
                else:
                    for nome_susp, info_susp in sorted(suspensos_ativos.items()):
                        col_nome, col_remover = st.columns([4, 1])
                        texto_susp = f"- **{nome_susp}** — suspenso(a) até {info_susp['data_fim'].strftime('%d/%m/%Y')}"
                        if info_susp["motivo"]:
                            texto_susp += f" — *{info_susp['motivo']}*"
                        col_nome.markdown(texto_susp)
                        if col_remover.button("Remover", key=f"remover_susp_{nome_susp}"):
                            sh_conn = get_connection()
                            if remover_suspensao(sh_conn, nome_susp):
                                obter_suspensoes.clear()
                                st.success(f"Suspensão de {nome_susp} removida.")
                                time.sleep(2.5)
                                st.rerun()

        with aba_sem_escala:
            col_sem_ini, col_sem_fim = st.columns(2)
            with col_sem_ini:
                data_sem_inicio = st.date_input("De:", value=date.today().replace(day=1), format="DD/MM/YYYY", key="sem_escala_data_inicio")
            with col_sem_fim:
                data_sem_fim = st.date_input("Até:", value=date.today() + timedelta(days=30), format="DD/MM/YYYY", key="sem_escala_data_fim")

            if data_sem_fim < data_sem_inicio:
                st.error("A data final não pode ser anterior à data inicial.")
            else:
                leitores_que_serviram = set()
                for r in escala_data:
                    data_evento_r = extrair_data_evento(str(r.get('DIA', '')))
                    if data_evento_r is not None and data_sem_inicio <= data_evento_r <= data_sem_fim:
                        for campo in ('COMENTARISTA', 'LEITURA1', 'LEITURA2'):
                            nome_campo = str(r.get(campo, '')).strip()
                            if nome_campo:
                                leitores_que_serviram.add(nome_campo.strip().upper())

                leitores_sem_escala = [nome for nome in lista_todos_leitores if nome.strip().upper() not in leitores_que_serviram]

                if not leitores_sem_escala:
                    st.success("Todos os leitores cadastrados já serviram nesse período!")
                else:
                    st.write(f"**{len(leitores_sem_escala)} leitor(es) ainda não serviram entre {data_sem_inicio.strftime('%d/%m/%Y')} e {data_sem_fim.strftime('%d/%m/%Y')}:**")
                    for nome_sem_escala in leitores_sem_escala:
                        st.markdown(f"- {nome_sem_escala}")

        with aba_trava:
            st.write("Trave um dia específico para impedir que os leitores se escalem sozinhos (botão \"Servir\") "
                     "nesse dia, em qualquer horário ou função. O ADM continua podendo alterar a escala normalmente "
                     "(inclusive digitando um nome manualmente, sem precisar que a pessoa esteja cadastrada).")

            data_travar = st.date_input("Dia a travar:", format="DD/MM/YYYY", key="trava_data_input")
            motivo_trava = st.text_input("Motivo (opcional, exibido aos leitores):", key="trava_motivo_input")

            if st.button("🔒 Travar este dia", key="btn_travar_dia"):
                sh_conn = get_connection()
                travar_dia(sh_conn, data_travar.strftime("%d/%m/%Y"), motivo_trava.strip())
                obter_datas_travadas.clear()
                st.success(f"Dia {data_travar.strftime('%d/%m/%Y')} travado com sucesso.")
                time.sleep(2.5)
                st.rerun()

            st.markdown("---")
            st.write("**Dias atualmente travados:**")
            if not datas_travadas_data:
                st.info("Nenhum dia travado no momento.")
            else:
                for data_travada in sorted(datas_travadas_data.keys()):
                    motivo_atual = datas_travadas_data[data_travada]
                    col_data_trava, col_destravar = st.columns([4, 1])
                    texto_trava = f"- 🔒 **{data_travada.strftime('%d/%m/%Y')}**"
                    if motivo_atual:
                        texto_trava += f" — *{motivo_atual}*"
                    col_data_trava.markdown(texto_trava)
                    if col_destravar.button("Destravar", key=f"destravar_{data_travada.isoformat()}"):
                        sh_conn = get_connection()
                        if destravar_dia(sh_conn, data_travada.strftime("%d/%m/%Y")):
                            obter_datas_travadas.clear()
                            st.success(f"Dia {data_travada.strftime('%d/%m/%Y')} destravado.")
                            time.sleep(2.5)
                            st.rerun()

        with aba_limites:
            st.write("Defina quantas vezes por mês leitores e comentaristas podem servir. O **limite padrão** vale sempre; "
                     "o **limite temporário** sobrepõe o padrão até a data final da vigência (inclusive) e, depois dela, "
                     "o app volta sozinho ao padrão. O ADM não tem limite.")
            limites_atuais = obter_limites_servico()
            hoje_lim = agora_brasil().date()
            for tipo_lim, rotulo_lim in (("LEITOR", "Leitores (perfil 1)"), ("COMENTARISTA", "Comentaristas (perfil 2)")):
                L = limites_atuais[tipo_lim]
                valor_vig, eh_temp = limite_vigente(tipo_lim, limites_atuais, hoje_lim)
                st.markdown("---")
                st.markdown(f"**{rotulo_lim}**")
                st.write(f"Limite em vigor hoje: **{valor_vig}** serviços/mês" + (" (temporário)" if eh_temp else " (padrão)"))
                st.write(f"Limite padrão: **{L['padrao']}**")
                if L["temp"] is not None and L["fim"] is not None:
                    if hoje_lim <= L["fim"]:
                        st.write(f"Limite temporário: **{L['temp']}** até **{L['fim'].strftime('%d/%m/%Y')}**")
                    else:
                        st.write(f"Limite temporário expirado (era {L['temp']} até {L['fim'].strftime('%d/%m/%Y')}); vale o padrão.")
                else:
                    st.write("Limite temporário: nenhum")

                col_p1, col_p2 = st.columns([2, 1])
                novo_padrao = col_p1.number_input("Novo limite padrão:", min_value=1, max_value=31, value=int(L["padrao"]), step=1, key=f"lim_padrao_{tipo_lim}")
                col_p2.write("")
                col_p2.write("")
                if col_p2.button("Salvar padrão", key=f"btn_lim_padrao_{tipo_lim}"):
                    try:
                        salvar_limite_servico(get_connection(), tipo_lim, padrao=novo_padrao)
                        st.success(f"Limite padrão de {rotulo_lim.split(' (')[0].lower()} alterado para {int(novo_padrao)}.")
                        time.sleep(2.0)
                        st.rerun()
                    except Exception as erro_lim:
                        st.error(f"Não foi possível salvar: {erro_lim}")

                col_t1, col_t2 = st.columns(2)
                novo_temp = col_t1.number_input("Novo limite temporário:", min_value=1, max_value=31, value=int(L["temp"]) if L["temp"] else int(L["padrao"]), step=1, key=f"lim_temp_{tipo_lim}")
                nova_fim = col_t2.date_input("Vale até (data final):", value=max(hoje_lim, L["fim"]) if L["fim"] else hoje_lim, min_value=hoje_lim, format="DD/MM/YYYY", key=f"lim_fim_{tipo_lim}")
                col_b1, col_b2 = st.columns(2)
                if col_b1.button("Aplicar limite temporário", key=f"btn_lim_temp_{tipo_lim}"):
                    try:
                        salvar_limite_servico(get_connection(), tipo_lim, temp=novo_temp, fim=nova_fim)
                        st.success(f"Limite temporário de {int(novo_temp)} aplicado até {nova_fim.strftime('%d/%m/%Y')}.")
                        time.sleep(2.0)
                        st.rerun()
                    except Exception as erro_lim:
                        st.error(f"Não foi possível salvar: {erro_lim}")
                if L["temp"] is not None and col_b2.button("Remover limite temporário", key=f"btn_lim_rem_{tipo_lim}"):
                    try:
                        salvar_limite_servico(get_connection(), tipo_lim, temp=None, fim=None)
                        st.success("Limite temporário removido; vale o padrão.")
                        time.sleep(2.0)
                        st.rerun()
                    except Exception as erro_lim:
                        st.error(f"Não foi possível salvar: {erro_lim}")

elif st.session_state.pagina == "orientacoes":
    # Página de orientações guardada no GitHub, ao lado do app.py (arquivo orientacoes.html);
    # só aparece para quem fez login. Altura do quadro ajustada pelo próprio HTML (sem rolagem interna).
    caminho_orientacoes = Path(__file__).resolve().parent / "orientacoes.html"
    try:
        html_orientacoes = caminho_orientacoes.read_text(encoding="utf-8")
    except Exception:
        html_orientacoes = None
    if html_orientacoes:
        components.html(html_orientacoes, height=1800, scrolling=False)
    else:
        st.subheader("Orientações para os leitores")
        st.info("As orientações ainda não foram publicadas (arquivo orientacoes.html ausente ao lado do app.py).")
    # Materiais extras cadastrados pelo ADM em "Menu ADM > Inserir Manuais" (PDFs ou links).
    manuais_lista = obter_manuais()
    if manuais_lista:
        st.markdown("**Outros materiais**")
        for manual in manuais_lista:
            st.link_button(manual["TITULO"], url_abrir_manual(manual["LINK"]), use_container_width=True)

elif st.session_state.pagina == "escala_geral":
    st.subheader("Escala Geral do Mês")

    # Por padrão mostra TODAS as datas da escala a partir de hoje (com ou sem leitores escalados).
    _datas_escala = [extrair_data_evento(str(r.get('DIA', ''))) for r in escala_data]
    _datas_escala = [d for d in _datas_escala if d is not None]
    data_fim_padrao_escala_geral = max([date.today()] + _datas_escala)

    col_data_ini, col_data_fim = st.columns(2)
    with col_data_ini:
        data_filtro_inicio = st.date_input("De:", value=date.today(), format="DD/MM/YYYY", key="escala_geral_data_inicio")
    with col_data_fim:
        data_filtro_fim = st.date_input("Até:", value=data_fim_padrao_escala_geral, format="DD/MM/YYYY", key="escala_geral_data_fim")

    if data_filtro_fim < data_filtro_inicio:
        st.error("A data final não pode ser anterior à data inicial.")
    else:
        algum_evento = False
        for idx, row in eventos_em_ordem_cronologica(escala_data):
            data_evento = extrair_data_evento(str(row.get('DIA', '')))
            if data_evento is not None and not (data_filtro_inicio <= data_evento <= data_filtro_fim):
                continue
            algum_evento = True
            renderizar_evento(idx, row, modo_aguardando=False)

        if not algum_evento:
            st.info("Nenhum evento encontrado nesse intervalo de datas.")

elif st.session_state.pagina == "minha_escala":
    st.subheader("Minha Escala")
    st.info(f"Exibindo eventos agendados para: {st.session_state.user_name}")
    
    encontrou = False
    for idx, row in eventos_em_ordem_cronologica(escala_data):
        if not evento_e_hoje_ou_futuro(row):
            continue
        c = str(row.get('COMENTARISTA', '')).strip().upper()
        l1 = str(row.get('LEITURA1', '')).strip().upper()
        l2 = str(row.get('LEITURA2', '')).strip().upper()
        u = st.session_state.user_name.upper()
        
        if c == u or l1 == u or l2 == u:
            encontrou = True
            renderizar_evento(idx, row, modo_aguardando=False)
            
    if not encontrou:
        st.write("Você não possui escalas ativas no momento.")

elif st.session_state.pagina == "exibir_escala":
    st.subheader("Exibir Escala (PDF)")

    col_pdf_ini, col_pdf_fim = st.columns(2)
    with col_pdf_ini:
        pdf_data_inicio = st.date_input("De:", value=date.today(), format="DD/MM/YYYY", key="pdf_escala_data_inicio")
    with col_pdf_fim:
        pdf_data_fim = st.date_input("Até:", value=date.today() + timedelta(days=30), format="DD/MM/YYYY", key="pdf_escala_data_fim")

    if pdf_data_fim < pdf_data_inicio:
        st.error("A data final não pode ser anterior à data inicial.")
    else:
        st.write("Gerando PDF estruturado:")

        class PDF(FPDF):
            def header(self):
                self.set_font('Arial', 'B', 14)
                self.cell(190, 10, 'Escala Geral do Mes', 0, 1, 'L')
                self.ln(5)
            def footer(self):
                self.set_y(-15)
                self.set_font('Arial', 'I', 8)
                self.cell(190, 10, f'Pagina {self.page_no()}', 0, 0, 'C')

        pdf = PDF()
        pdf.add_page()

        algum_evento_pdf = False
        for _, row in eventos_em_ordem_cronologica(escala_data):
            dia = str(row.get('DIA', ''))
            horario = str(row.get('HORARIO', ''))
            solenidade = str(row.get('SOLENIDADE', 'NÃO')).strip().upper()
            comentarista = str(row.get('COMENTARISTA', '')).strip() or 'Vago'
            l1 = str(row.get('LEITURA1', '')).strip() or 'Vago'
            l2 = str(row.get('LEITURA2', '')).strip() or 'Vago'

            data_evento_pdf = extrair_data_evento(dia)
            if data_evento_pdf is not None and not (pdf_data_inicio <= data_evento_pdf <= pdf_data_fim):
                continue
            algum_evento_pdf = True

            mostrar_comentarista = deve_exibir_comentarista(row)
            mostrar_l2 = deve_exibir_leitura2(row)

            texto_cabecalho = f"Data: {dia} - Horario: {horario}"
            if solenidade == 'SIM':
                texto_cabecalho += " (Solenidade)"
            if eh_dia_4(dia):
                texto_cabecalho += " (Missa da Saude)"

            pdf.set_font("Arial", 'B', 10)
            pdf.cell(190, 7, texto_cabecalho.encode('latin-1', 'replace').decode('latin-1'), 0, 1, 'L')

            pdf.set_font("Arial", '', 10)
            if mostrar_comentarista:
                pdf.cell(190, 6, f"  - COMENTARISTA: {comentarista}".encode('latin-1', 'replace').decode('latin-1'), 0, 1, 'L')
            pdf.cell(190, 6, f"  - 1a LEITURA: {l1}".encode('latin-1', 'replace').decode('latin-1'), 0, 1, 'L')
            if mostrar_l2:
                pdf.cell(190, 6, f"  - 2a LEITURA: {l2}".encode('latin-1', 'replace').decode('latin-1'), 0, 1, 'L')

            pdf.ln(4)

        if not algum_evento_pdf:
            st.info("Nenhum evento encontrado nesse intervalo de datas.")
        else:
            pdf_bytes = bytes(pdf.output())
            b64_pdf = base64.b64encode(pdf_bytes).decode('utf-8')
            st.markdown(f"""
                <a href="data:application/pdf;base64,{b64_pdf}" target="_blank" rel="noopener noreferrer" download="escala_leitores.pdf"
                   style="display:block; text-align:center; background:#0D1B2A; color:#E0E2E5; border:3.5px solid #8C6D4F;
                          border-radius:24px; padding:12px 6px; font-size:18px; font-weight:700; text-decoration:none;
                          margin-top:10px; font-family:sans-serif;">
                    📄 Abrir / Baixar / Compartilhar Escala em PDF
                </a>
            """, unsafe_allow_html=True)
            st.caption("Toque no link para abrir o PDF. A partir da tela de visualização do seu celular, use as opções de baixar, imprimir ou compartilhar.")

elif st.session_state.pagina == "aguardando":
    st.subheader("Aguardando Leitores (Vagas Pendentes)")
    encontrou_vaga = False
    for idx, row in eventos_em_ordem_cronologica(escala_data):
        if not evento_e_hoje_ou_futuro(row):
            continue
        mostrar_comentarista = deve_exibir_comentarista(row)
        mostrar_l2 = deve_exibir_leitura2(row)
        c = str(row.get('COMENTARISTA', '')).strip()
        l1 = str(row.get('LEITURA1', '')).strip()
        l2 = str(row.get('LEITURA2', '')).strip()
        
        if (not l1) or (mostrar_comentarista and not c) or (mostrar_l2 and not l2):
            encontrou_vaga = True
            renderizar_evento(idx, row, modo_aguardando=True)
            
    if not encontrou_vaga:
        st.success("Parabéns! Não há vagas pendentes no momento.")

elif st.session_state.pagina == "coletar_intencoes":
    st.subheader("Coletar Intenções")
    st.write("Selecione a data e o horário da missa, e preencha as intenções que quiser enviar. Pelo menos uma categoria precisa ser preenchida.")

    # Limpa os campos ANTES de instanciar os widgets (não dá pra mexer em
    # st.session_state de uma key depois que o widget dela já foi criado na
    # mesma execução — por isso o sinalizador é setado no envio e consumido
    # aqui, no início da página, antes de qualquer text_area/selectbox nascer).
    if st.session_state.get("intencoes_limpar_campos"):
        for campo_texto in ["int_almas", "int_falecido", "int_setimo",
                             "int_aniversario", "int_bodas", "int_saude"]:
            st.session_state[campo_texto] = ""
        st.session_state["horario_intencao_select"] = None
        st.session_state["intencoes_limpar_campos"] = False

    data_intencao = st.date_input("Data da missa:", format="DD/MM/YYYY", key="data_intencao_input")
    horarios_padrao_data = obter_horarios_padrao()
    opcoes_horario_intencao = horarios_disponiveis_para_data(data_intencao, escala_data, horarios_padrao_data)

    if not opcoes_horario_intencao:
        st.warning("Não há missa cadastrada na Escala para essa data. Selecione outra data ou contate a coordenação.")
    else:
        with st.container(key="destaque_horario_intencao"):
            horario_intencao = st.selectbox("Horário da missa:", opcoes_horario_intencao, index=None, placeholder="Selecione o horário...", key="horario_intencao_select")

        st.markdown("---")
        txt_almas = st.text_area("Intenções pelas Almas (um nome por linha):", key="int_almas")
        txt_falecido = st.text_area("Falecido(a) Hoje (um nome por linha):", key="int_falecido")
        txt_setimo = st.text_area("Missa de Sétimo Dia (um nome por linha):", key="int_setimo")
        txt_aniversario = st.text_area("Aniversário Natalício (um nome por linha):", key="int_aniversario")
        txt_bodas = st.text_area("Bodas (um nome por linha):", key="int_bodas")
        txt_saude = st.text_area("Intenções pela Saúde (um nome por linha):", key="int_saude")

        if st.button("Enviar Intenções"):
            algum_preenchido = any([
                txt_almas.strip(), txt_falecido.strip(), txt_setimo.strip(),
                txt_aniversario.strip(), txt_bodas.strip(), txt_saude.strip()
            ])
            if not horario_intencao:
                st.error("Selecione o horário da missa.")
            elif not algum_preenchido:
                st.error("Preencha pelo menos uma categoria de intenção.")
            else:
                with st.spinner("Enviando intenções..."):
                    try:
                        sh_conn = get_connection()
                        data_str = data_intencao.strftime("%d/%m/%Y")
                        linha_gravada = salvar_intencao(sh_conn, data_str, horario_intencao, {
                            "Intenções pelas almas": txt_almas.strip(),
                            "Falecido(a) Hoje": txt_falecido.strip(),
                            "Missa de sétimo dia": txt_setimo.strip(),
                            "Aniversário Natalício": txt_aniversario.strip(),
                            "Bodas": txt_bodas.strip(),
                            "Intenções pela Saúde": txt_saude.strip(),
                        })
                        sufixo_linha = f" (linha {linha_gravada} da planilha)" if linha_gravada else ""
                        st.success(f"Intenções enviadas para {data_str} às {horario_intencao}!{sufixo_linha}")

                        # Só sinaliza aqui; a limpeza de fato acontece no início da página,
                        # antes dos widgets serem recriados (ver comentário lá em cima).
                        st.session_state["intencoes_limpar_campos"] = True

                        time.sleep(3)
                        st.rerun()
                    except Exception as e:
                        st.error("Erro ao salvar a intenção. Veja o detalhe abaixo e avise a coordenação se persistir:")
                        st.exception(e)

elif st.session_state.pagina == "intencoes_lote":
    st.subheader("Intenções em Lote")

    if not pode_lote_intencoes:
        st.error("Esta funcionalidade é exclusiva do perfil ADM.")
        st.stop()

    st.write("Insira a mesma intenção em **todas as missas de um período**, de uma só vez. "
             "Cada categoria preenchida vira um lote: uma linha nova na aba 'Respostas' para cada missa do período.")

    # Limpeza dos campos ANTES de instanciar os widgets (mesmo padrão de 'Coletar Intenções':
    # não dá pra mexer no session_state de uma key depois que o widget dela nasceu).
    # Só limpa as categorias cujo lote foi gravado; as que falharam ficam preenchidas pra tentar de novo.
    for chave_limpar in st.session_state.get("lote_limpar_keys", []):
        st.session_state[chave_limpar] = ""
    st.session_state["lote_limpar_keys"] = []

    hoje_lote = agora_brasil().date()
    # Missas passadas são apagadas automaticamente da aba 'Respostas', então o período começa em hoje.
    for chave_data in ("lote_data_inicio", "lote_data_fim"):
        valor_atual = st.session_state.get(chave_data)
        if valor_atual is not None and valor_atual < hoje_lote:
            st.session_state[chave_data] = hoje_lote

    # --- Relatório do último lote executado (persiste na tela até o ADM fechá-lo) ---
    relatorio_lote = st.session_state.get("lote_relatorio")
    if relatorio_lote:
        total_ok = sum(1 for r in relatorio_lote["itens"] if r["ok"])
        total_falhas = len(relatorio_lote["itens"]) - total_ok
        st.markdown("### Relatório do lote")
        if total_falhas == 0:
            st.success(f"Lote concluído: {total_ok} categoria(s) inserida(s) em {relatorio_lote['qtd_missas']} missa(s).")
        else:
            st.warning(f"Lote concluído com falhas: {total_ok} categoria(s) inserida(s), {total_falhas} com erro (os campos delas continuam preenchidos abaixo para tentar de novo).")
        st.caption(f"Período: {relatorio_lote['periodo']} · {relatorio_lote['qtd_missas']} missa(s) em {relatorio_lote['qtd_dias']} dia(s) · executado em {relatorio_lote['carimbo']}")
        st.table([
            {
                "Categoria": r["categoria"],
                "Nomes": r["qtd_nomes"],
                "Missas": r["qtd_missas"] if r["ok"] else 0,
                "Linhas na planilha": r["linhas"] if r["ok"] else "—",
                "Situação": "✅ Inserido" if r["ok"] else "❌ Falhou",
            }
            for r in relatorio_lote["itens"]
        ])
        for r in relatorio_lote["itens"]:
            if not r["ok"]:
                st.error(f"{r['categoria']}: {r['erro']}")
            elif r.get("aviso"):
                st.warning(f"{r['categoria']}: {r['aviso']}")
        if relatorio_lote["dias_sem_missa"]:
            st.caption("Dias do período sem missa cadastrada (ficaram de fora): " + ", ".join(relatorio_lote["dias_sem_missa"]))
        with st.expander("Missas contempladas no lote"):
            st.write("\n".join(f"- {m}" for m in relatorio_lote["missas"]))
        if st.button("Fechar relatório", key="lote_fechar_relatorio"):
            st.session_state["lote_relatorio"] = None
            st.rerun()
        st.markdown("---")

    # --- Período ---
    col_ini, col_fim = st.columns(2)
    data_inicio_lote = col_ini.date_input("De:", value=hoje_lote, min_value=hoje_lote, format="DD/MM/YYYY", key="lote_data_inicio")
    data_fim_lote = col_fim.date_input("Até:", value=hoje_lote, min_value=hoje_lote, format="DD/MM/YYYY", key="lote_data_fim")

    if data_fim_lote < data_inicio_lote:
        st.error("A data final não pode ser anterior à data inicial.")
        st.stop()

    horarios_padrao_lote = obter_horarios_padrao()
    missas_lote, dias_sem_missa_lote = listar_missas_periodo(data_inicio_lote, data_fim_lote, escala_data, horarios_padrao_lote)
    qtd_dias_lote = len({d for d, _ in missas_lote})

    if not missas_lote:
        st.warning("Nenhuma missa encontrada nesse período (nem na tabela Horarios_Padrao, nem na Escala). Escolha outro período.")
        st.stop()

    st.info(f"{len(missas_lote)} missa(s) em {qtd_dias_lote} dia(s) neste período — cada categoria preenchida será inserida em todas elas.")
    if dias_sem_missa_lote:
        st.caption("Sem missa cadastrada (ficam de fora): " + ", ".join(d.strftime("%d/%m") for d in dias_sem_missa_lote))
    with st.expander("Ver as missas do período"):
        st.write("\n".join(f"- {d.strftime('%d/%m/%Y')} às {h}" for d, h in missas_lote))

    st.markdown("---")

    # --- Um campo por categoria (um lote por categoria preenchida) ---
    textos_lote = {}
    for rotulo, coluna, chave_campo in CATEGORIAS_INTENCAO_LOTE:
        textos_lote[chave_campo] = st.text_area(f"{rotulo} (um nome por linha):", key=chave_campo)

    categorias_preenchidas_lote = [
        (rotulo, coluna, chave_campo, textos_lote[chave_campo].strip())
        for rotulo, coluna, chave_campo in CATEGORIAS_INTENCAO_LOTE
        if textos_lote[chave_campo].strip()
    ]

    if not st.session_state.get("lote_confirmando"):
        if st.button("Inserir em lote", key="lote_btn_inserir"):
            if not categorias_preenchidas_lote:
                st.error("Preencha pelo menos uma categoria para criar um lote.")
            else:
                st.session_state["lote_confirmando"] = True
                st.rerun()
    else:
        if not categorias_preenchidas_lote:
            st.session_state["lote_confirmando"] = False
            st.rerun()
        total_linhas_lote = len(categorias_preenchidas_lote) * len(missas_lote)
        st.warning(
            f"Confirmar? Serão criados {len(categorias_preenchidas_lote)} lote(s) "
            f"({', '.join(c[0] for c in categorias_preenchidas_lote)}), "
            f"um para cada categoria, em {len(missas_lote)} missa(s) — {total_linhas_lote} linha(s) novas na aba 'Respostas'."
        )
        col_conf, col_canc = st.columns(2)
        confirmou = col_conf.button("✅ Confirmar inserção", key="lote_btn_confirmar")
        cancelou = col_canc.button("Cancelar", key="lote_btn_cancelar")

        if cancelou:
            st.session_state["lote_confirmando"] = False
            st.rerun()

        if confirmou:
            itens_relatorio = []
            chaves_para_limpar = []
            momento_execucao = agora_brasil()
            carimbo_execucao = momento_execucao.strftime("%d/%m/%Y %H:%M:%S")
            erro_conexao = ""
            try:
                sh_lote = get_connection()
            except Exception as e:
                sh_lote = None
                erro_conexao = str(e)

            for ordem_lote, (rotulo, coluna, chave_campo, texto) in enumerate(categorias_preenchidas_lote, start=1):
                qtd_nomes = len([l for l in texto.splitlines() if l.strip()])
                item = {"categoria": rotulo, "qtd_nomes": qtd_nomes, "qtd_missas": len(missas_lote),
                        "ok": False, "linhas": "", "erro": "", "aviso": ""}
                with st.spinner(f"Inserindo lote: {rotulo}..."):
                    try:
                        if sh_lote is None:
                            raise Exception(f"Sem conexão com a planilha: {erro_conexao}")
                        primeira, ultima = salvar_intencoes_em_lote(sh_lote, coluna, texto, missas_lote, carimbo=carimbo_execucao)
                        item["ok"] = True
                        if primeira and ultima:
                            item["linhas"] = f"{primeira} a {ultima}" if primeira != ultima else f"{primeira}"
                        else:
                            item["linhas"] = "(gravado)"
                        chaves_para_limpar.append(chave_campo)
                    except Exception as e:
                        item["erro"] = str(e)

                    # Registra no histórico (é o que permite excluir o lote depois). Se só isso
                    # falhar, as intenções já estão gravadas: avisa em vez de marcar o lote como falho.
                    if item["ok"]:
                        try:
                            # ano-mês-dia-hora no ID: a ordenação alfabética vira ordem cronológica
                            id_lote = "L" + momento_execucao.strftime("%Y%m%d%H%M%S") + f"-{ordem_lote}"
                            registrar_lote(sh_lote, id_lote, carimbo_execucao, st.session_state.user_name, rotulo,
                                           coluna, data_inicio_lote, data_fim_lote, missas_lote, qtd_nomes, texto)
                        except Exception as e:
                            item["aviso"] = ("As intenções foram gravadas, mas o lote não pôde ser registrado no "
                                             f"histórico (não aparecerá na tela de exclusão de lotes): {e}")
                itens_relatorio.append(item)

            st.session_state["lote_relatorio"] = {
                "itens": itens_relatorio,
                "periodo": f"{data_inicio_lote.strftime('%d/%m/%Y')} a {data_fim_lote.strftime('%d/%m/%Y')}",
                "qtd_missas": len(missas_lote),
                "qtd_dias": qtd_dias_lote,
                "carimbo": carimbo_execucao,
                "dias_sem_missa": [d.strftime("%d/%m/%Y") for d in dias_sem_missa_lote],
                "missas": [f"{d.strftime('%d/%m/%Y')} às {h}" for d, h in missas_lote],
            }
            st.session_state["lote_limpar_keys"] = chaves_para_limpar
            st.session_state["lote_confirmando"] = False
            st.rerun()

elif st.session_state.pagina == "lotes_intencoes":
    st.subheader("Lotes de Intenções")

    if not is_adm:
        st.error("Esta funcionalidade é exclusiva do perfil ADM.")
        st.stop()

    st.write("Veja os lotes criados em **Intenções em Lote** e exclua os que foram feitos por engano. "
             "Excluir um lote apaga da aba 'Respostas' só as linhas que ele criou — intenções lançadas de outra forma não são tocadas.")
    st.caption("Aparecem aqui os lotes criados a partir desta versão do app. Lotes antigos não têm registro e não podem ser excluídos por esta tela.")

    mensagem_exclusao = st.session_state.pop("lote_exclusao_msg", None)
    if mensagem_exclusao:
        st.success(mensagem_exclusao)

    try:
        sh_lotes_tela = get_connection()
        lotes_registrados = listar_lotes(sh_lotes_tela)
        valores_respostas_tela = sh_lotes_tela.worksheet("Respostas").get_all_values()
    except Exception as e:
        st.error("Não foi possível ler os lotes agora. Detalhe:")
        st.exception(e)
        st.stop()

    if st.button("🔄 Atualizar", key="lotes_btn_atualizar"):
        st.rerun()

    lotes_ativos = [l for l in lotes_registrados if l.get("STATUS", "").strip().upper() != "EXCLUÍDO"]
    lotes_excluidos = [l for l in lotes_registrados if l.get("STATUS", "").strip().upper() == "EXCLUÍDO"]

    if not lotes_ativos:
        st.info("Nenhum lote ativo no momento.")

    for lote in lotes_ativos:
        id_lote = lote["ID_LOTE"]
        try:
            linhas_do_lote = localizar_linhas_do_lote(valores_respostas_tela, lote)
            erro_localizar = None
        except Exception as e:
            linhas_do_lote = None
            erro_localizar = str(e)

        with st.container(border=True):
            st.markdown(f"**{lote.get('CATEGORIA', '')}**  ·  `{id_lote}`")
            st.caption(f"Criado em {lote.get('CRIADO_EM', '')} por {lote.get('CRIADO_POR', '')}  ·  "
                       f"Período {lote.get('PERIODO_INICIO', '')} a {lote.get('PERIODO_FIM', '')}  ·  "
                       f"{lote.get('QTD_MISSAS', '')} missa(s)  ·  {lote.get('QTD_NOMES', '')} nome(s)")
            nomes_lote = [n.strip() for n in lote.get("TEXTO", "").splitlines() if n.strip()]
            resumo_nomes = ", ".join(nomes_lote[:6]) + (f" … (+{len(nomes_lote) - 6})" if len(nomes_lote) > 6 else "")
            st.write(f"Nomes: {resumo_nomes}")

            if erro_localizar:
                st.error(erro_localizar)
                continue

            esperadas = lote.get("QTD_MISSAS", "?")
            st.write(f"Linhas na planilha agora: **{len(linhas_do_lote)}** de {esperadas}")
            if len(linhas_do_lote) < len(missas_do_lote(lote)):
                st.caption("As linhas que faltam já foram apagadas (missa que já passou) ou removidas manualmente.")

            if st.session_state.get("lote_excluindo") == id_lote:
                if linhas_do_lote:
                    st.warning(f"Apagar definitivamente este lote? {len(linhas_do_lote)} linha(s) serão removidas da aba 'Respostas'. Não dá para desfazer.")
                else:
                    st.warning("Este lote não tem mais linhas na planilha. Confirmar apenas marca o lote como excluído no histórico.")
                col_ok, col_nao = st.columns(2)
                if col_ok.button("✅ Confirmar exclusão", key=f"lote_del_ok_{id_lote}"):
                    try:
                        with st.spinner("Excluindo lote..."):
                            apagadas = excluir_lote(sh_lotes_tela, lote, st.session_state.user_name)
                        st.session_state["lote_exclusao_msg"] = f"Lote {id_lote} ({lote.get('CATEGORIA', '')}) excluído: {apagadas} linha(s) removida(s) da aba 'Respostas'."
                        st.session_state["lote_excluindo"] = None
                        st.rerun()
                    except Exception as e:
                        st.error("Erro ao excluir o lote. Veja o detalhe e confira a aba 'Respostas':")
                        st.exception(e)
                if col_nao.button("Cancelar", key=f"lote_del_cancel_{id_lote}"):
                    st.session_state["lote_excluindo"] = None
                    st.rerun()
            else:
                if st.button("🗑️ Excluir este lote", key=f"lote_del_{id_lote}"):
                    st.session_state["lote_excluindo"] = id_lote
                    st.rerun()

    if lotes_excluidos:
        with st.expander(f"Lotes já excluídos ({len(lotes_excluidos)})"):
            st.table([
                {
                    "Lote": l["ID_LOTE"],
                    "Categoria": l.get("CATEGORIA", ""),
                    "Período": f"{l.get('PERIODO_INICIO', '')} a {l.get('PERIODO_FIM', '')}",
                    "Excluído em": l.get("EXCLUIDO_EM", ""),
                    "Excluído por": l.get("EXCLUIDO_POR", ""),
                }
                for l in lotes_excluidos
            ])

elif st.session_state.pagina == "ver_intencoes":
    st.subheader("Intenções da Santa Missa")
    st.markdown("Selecione abaixo a **Data e o Horário da Missa**:")

    try:
        sh_conn = get_connection()
        ws_resp = sh_conn.worksheet("Respostas")
        respostas_data = ws_resp.get_all_records()

        # Mapa: versão normalizada do cabeçalho -> nome real da coluna na planilha
        # (permite achar a coluna certa mesmo com espaço extra, acento diferente ou maiúsculas/minúsculas)
        colunas_reais = list(respostas_data[0].keys()) if respostas_data else []
        mapa_colunas = {normalizar_chave(c): c for c in colunas_reais}

        def obter_coluna_real(nome_alvo):
            return mapa_colunas.get(normalizar_chave(nome_alvo))

        if 'popup_horarios_invalidos_vistos' not in st.session_state:
            st.session_state.popup_horarios_invalidos_vistos = set()

        horarios_padrao_data = obter_horarios_padrao()

        def combinacao_e_valida(d_val, h_val):
            """Mesmo critério usado em 'Coletar Intenções' e 'Cadastrar Roteiro':
            o horário precisa estar na lista fechada (Horarios_Padrao, com fallback pra Escala)
            válida para aquela data — não precisa que a Escala já tenha essa linha cadastrada."""
            data_obj = extrair_data_evento(d_val)
            if data_obj is None:
                return False
            horarios_ok = horarios_disponiveis_para_data(data_obj, escala_data, horarios_padrao_data)
            return normalizar_horario(h_val) in horarios_ok

        opcoes_missas = []
        dados_ordenacao_missas = {}
        chaves_vistas = set()
        combinacoes_invalidas = []
        for r in respostas_data:
            d_val = str(r.get('Data', r.get('DATA', ''))).strip()
            h_val = str(r.get('Horário da Missa', r.get('Horario da Missa', r.get('HORARIO', '')))).strip()
            if not (d_val and h_val):
                continue

            if not combinacao_e_valida(d_val, h_val):
                combinacoes_invalidas.append((d_val, h_val))
                continue  # não é um horário válido pra essa data - não entra na lista de seleção

            chave = (normalizar_chave(d_val), normalizar_chave(h_val))
            if chave not in chaves_vistas:
                chaves_vistas.add(chave)
                texto_opcao = f"{d_val} - {h_val}"
                opcoes_missas.append(texto_opcao)
                data_obj = extrair_data_evento(d_val)
                dados_ordenacao_missas[texto_opcao] = (
                    data_obj if data_obj is not None else date.max,
                    normalizar_horario(h_val)
                )

        combinacoes_invalidas_unicas = sorted(set(combinacoes_invalidas))
        novas_invalidas = [c for c in combinacoes_invalidas_unicas if c not in st.session_state.popup_horarios_invalidos_vistos]

        if novas_invalidas:
            @st.dialog("Atenção")
            def _popup_horario_invalido():
                st.write("⚠️ **Atenção: horário inválido para esse dia!**")
                st.write("As combinações abaixo, enviadas no formulário de intenções, não correspondem a nenhum horário válido para a data:")
                for data_str, horario_str in novas_invalidas:
                    st.markdown(f"- {data_str} às {horario_str}")
                st.caption("Essas intenções não aparecem na lista de seleção abaixo. Corrija o horário na aba 'Respostas' ou avise a pessoa que preencheu.")
                if st.button("OK, entendi"):
                    st.session_state.popup_horarios_invalidos_vistos.update(novas_invalidas)
                    st.rerun()

            _popup_horario_invalido()

        if not opcoes_missas:
            st.info("Nenhuma intenção encontrada na planilha.")
        else:
            opcoes_missas_ordenadas = sorted(opcoes_missas, key=lambda opcao: dados_ordenacao_missas[opcao])
            missa_selecionada = st.selectbox("Selecione a Missa (Ticket):", opcoes_missas_ordenadas)

            if st.button("Gerar Relatório Consolidado"):
                partes = missa_selecionada.split(" - ", 1)
                dia_raw = partes[0].strip()
                horario_raw = partes[1].strip() if len(partes) > 1 else ""
                f_data = normalizar_chave(partes[0])
                f_horario = normalizar_chave(partes[1]) if len(partes) > 1 else ""

                registros_encontrados = []
                for r in respostas_data:
                    data_resp = normalizar_chave(r.get('Data', r.get('DATA', '')))
                    horario_resp = normalizar_chave(r.get('Horário da Missa', r.get('Horario da Missa', r.get('HORARIO', ''))))
                    if data_resp == f_data and horario_resp == f_horario:
                        registros_encontrados.append(r)

                if not registros_encontrados:
                    st.info("Nenhum registro encontrado para a missa selecionada.")
                else:
                    st.success(f"{len(registros_encontrados)} envio(s) encontrado(s) e mesclado(s) com sucesso!")
                    time.sleep(2.5)

                    URL_IMAGEM_CABECALHO_INTENCOES = "https://i.ibb.co/HLqFZgZK/logo-igreja.jpg"

                    def obter_imagem_cabecalho():
                        try:
                            req = urllib.request.Request(URL_IMAGEM_CABECALHO_INTENCOES, headers={'User-Agent': 'Mozilla/5.0'})
                            with urllib.request.urlopen(req, timeout=6) as resp:
                                return io.BytesIO(resp.read())
                        except Exception:
                            return None

                    class PDFIntencoes(FPDF):
                        def header(self):
                            if self.page_no() == 1:
                                imagem_cabecalho = obter_imagem_cabecalho()
                                if imagem_cabecalho:
                                    largura_img = 35
                                    x_img = (210 - largura_img) / 2
                                    try:
                                        imagem_cabecalho.seek(0)
                                        with PILImage.open(imagem_cabecalho) as img_pil:
                                            largura_px, altura_px = img_pil.size
                                        altura_img = largura_img * (altura_px / largura_px)
                                        imagem_cabecalho.seek(0)
                                        self.image(imagem_cabecalho, x=x_img, y=8, w=largura_img)
                                        self.set_y(8 + altura_img + 10)  # 1 cm de espaço até o título
                                    except Exception:
                                        pass
                                self.set_font('Arial', 'B', 14)
                                self.cell(190, 10, 'Intenções da Santa Missa'.encode('latin-1', 'replace').decode('latin-1'), 0, 1, 'C')
                                self.set_font('Arial', '', 11)
                                titulo_missa = missa_selecionada.encode('latin-1', 'replace').decode('latin-1')
                                self.cell(190, 8, titulo_missa, 0, 1, 'C')
                                self.ln(3)

                        def footer(self):
                            self.set_y(-15)
                            self.set_font('Arial', 'I', 8)
                            self.cell(190, 10, f'Pagina {self.page_no()}', 0, 0, 'C')

                    pdf = PDFIntencoes()
                    pdf.add_page()

                    # Categorias de intenção: nome de exibição -> nome "alvo" da coluna (resolvido de forma tolerante)
                    categorias_intencao_alvo = [
                        ("Pelas Almas", "Intenções pelas almas"),
                        ("Sétimo Dia", "Missa de sétimo dia"),
                        ("Aniversário Natalício", "Aniversário Natalício"),
                        ("Falecido(a) Hoje", "Falecido(a) Hoje"),
                        ("Bodas", "Bodas"),
                        ("Intenções pela Saúde", "Intenções pela Saúde"),
                    ]
                    categorias_intencao = [
                        (titulo, obter_coluna_real(alvo) or alvo)
                        for titulo, alvo in categorias_intencao_alvo
                    ]
                    mapa_categorias = dict(categorias_intencao)

                    def coletar_linhas(coluna):
                        linhas = []
                        for r in registros_encontrados:
                            valor = str(r.get(coluna, '')).strip()
                            if valor:
                                for linha_texto in valor.splitlines():
                                    linha_texto = linha_texto.strip()
                                    if linha_texto:
                                        linhas.append(linha_texto)
                        # Remove nomes duplicados (ex: a mesma pessoa pedida em duas remessas
                        # diferentes pra mesma missa) silenciosamente, sem avisar o operador.
                        return remover_duplicados_preservando_ordem(linhas)

                    # Cores por categoria, otimizadas para boa leitura impressa (tons escuros/saturados, não neon)
                    COR_ALMAS = (0, 0, 0)          # preto
                    COR_SETIMO_DIA = (95, 45, 130)  # roxo escuro
                    COR_FALECIDO = (165, 30, 30)    # vermelho escuro
                    COR_ANIVERSARIO = (25, 60, 130)  # azul escuro
                    COR_BODAS = (170, 90, 10)       # laranja escuro
                    COR_SAUDE = (30, 95, 45)        # verde escuro

                    # Mesma ordem usada na apresentação (.pptx), para manter consistência
                    ordem_categorias_pdf = [
                        ("Pelas Almas", "Intenções pelas Almas", COR_ALMAS),
                        ("Falecido(a) Hoje", "Falecido(a) Hoje", COR_FALECIDO),
                        ("Sétimo Dia", "Missa de Sétimo Dia", COR_SETIMO_DIA),
                        ("Aniversário Natalício", "Aniversário Natalício", COR_ANIVERSARIO),
                        ("Bodas", "Bodas", COR_BODAS),
                        ("Intenções pela Saúde", "Intenções pela Saúde", COR_SAUDE),
                    ]

                    # Junta as categorias com conteúdo antes de desenhar, pra saber de antemão
                    # o volume de texto e decidir o melhor aproveitamento da página.
                    categorias_preenchidas = []
                    for chave_categoria, titulo_exibicao, cor in ordem_categorias_pdf:
                        linhas_categoria = coletar_linhas(mapa_categorias[chave_categoria])
                        if linhas_categoria:
                            categorias_preenchidas.append((titulo_exibicao, linhas_categoria, cor))

                    # --- Layout em fluxo contínuo: preenche a coluna esquerda, depois a direita,
                    # sem espaço reservado fixo por categoria — maximiza o uso do espaço disponível.
                    # Fonte fixa (título 11 negrito, corpo 12), como sempre foi; quando há pouca
                    # intenção, só o ESPAÇAMENTO (altura de linha e respiro entre categorias)
                    # aumenta, pra ocupar melhor a página sem mexer no tamanho da letra. ---
                    Y_TOPO = pdf.get_y()
                    Y_FUNDO = 280.0
                    ALTURA_DISPONIVEL = Y_FUNDO - Y_TOPO
                    COLUNAS = [(10, 90), (105, 95)]  # (x, largura) esquerda e direita — sempre duas colunas

                    total_categorias = len(categorias_preenchidas)
                    total_linhas_texto = sum(len(linhas) for _, linhas, _ in categorias_preenchidas)

                    # Estimativa de altura (em mm) que o conteúdo ocuparia numa coluna só,
                    # no espaçamento padrão (título 6mm + texto 6mm por linha + respiro 4mm).
                    altura_base_coluna_unica = (total_categorias * (6 + 4)) + (total_linhas_texto * 6)

                    escala_espaco = 1.0
                    if total_linhas_texto > 0 and altura_base_coluna_unica <= ALTURA_DISPONIVEL and altura_base_coluna_unica > 0:
                        # Só entra em jogo quando o conteúdo já cabe numa coluna só — nesse caso,
                        # espalha mais o espaçamento pra usar melhor a altura da página. Teto de
                        # 1.8x pra não deixar linhas soltas demais quando há muito pouco texto.
                        escala_espaco = min(1.8, ALTURA_DISPONIVEL / altura_base_coluna_unica)
                        escala_espaco = max(1.0, escala_espaco)

                    FONTE_TITULO = 11  # fixa, como sempre foi
                    FONTE_TEXTO = 12   # fixa, como sempre foi
                    ALTURA_LINHA = 6 * escala_espaco
                    RESPIRO_CATEGORIA = 4 * escala_espaco

                    estado_fluxo = {"col": 0, "y": Y_TOPO}

                    def ir_para_proxima_coluna():
                        estado_fluxo["col"] += 1
                        if estado_fluxo["col"] >= len(COLUNAS):
                            pdf.add_page()
                            estado_fluxo["col"] = 0
                            estado_fluxo["y"] = pdf.get_y()
                        else:
                            estado_fluxo["y"] = Y_TOPO

                    def escrever_categoria_fluxo(titulo, linhas, cor):
                        if not linhas:
                            return
                        x, largura = COLUNAS[estado_fluxo["col"]]
                        if estado_fluxo["y"] + (2 * ALTURA_LINHA) > Y_FUNDO:
                            ir_para_proxima_coluna()
                            x, largura = COLUNAS[estado_fluxo["col"]]

                        pdf.set_text_color(*cor)
                        pdf.set_xy(x, estado_fluxo["y"])
                        pdf.set_font("Arial", 'B', FONTE_TITULO)
                        pdf.cell(largura, ALTURA_LINHA, titulo.encode('latin-1', 'replace').decode('latin-1'), 0, 2, 'L')
                        estado_fluxo["y"] = pdf.get_y()

                        pdf.set_font("Arial", '', FONTE_TEXTO)
                        for linha_texto in linhas:
                            if estado_fluxo["y"] + ALTURA_LINHA > Y_FUNDO:
                                ir_para_proxima_coluna()
                                x, largura = COLUNAS[estado_fluxo["col"]]
                            pdf.set_xy(x, estado_fluxo["y"])
                            pdf.multi_cell(largura, ALTURA_LINHA, linha_texto.encode('latin-1', 'replace').decode('latin-1'))
                            estado_fluxo["y"] = pdf.get_y()

                        estado_fluxo["y"] += RESPIRO_CATEGORIA

                    for titulo_exibicao, linhas_categoria, cor in categorias_preenchidas:
                        escrever_categoria_fluxo(titulo_exibicao, linhas_categoria, cor)

                    pdf.set_text_color(0, 0, 0)
                    pdf_bytes = bytes(pdf.output())
                    b64_pdf = base64.b64encode(pdf_bytes).decode('utf-8')

                    components.html(f"""
                        <div id="visualizador-pdf-conteudo-normal" style="font-family:sans-serif;">
                            <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:8px;">
                                <button id="btn-anterior" style="background:#0D1B2A; color:#FFFFFF; border:3px solid #8C6D4F; border-radius:18px; padding:8px 16px; font-weight:700; cursor:pointer;">◀ Anterior</button>
                                <span id="indicador-pagina" style="color:#5C3A21; font-weight:700;">Carregando...</span>
                                <button id="btn-proxima" style="background:#0D1B2A; color:#FFFFFF; border:3px solid #8C6D4F; border-radius:18px; padding:8px 16px; font-weight:700; cursor:pointer;">Próxima ▶</button>
                            </div>
                            <div style="text-align:center; overflow:auto; max-height:65vh; background:#FEFAE0; border:3.5px solid #8C6D4F; border-radius:12px; padding:8px;">
                                <canvas id="canvas-pdf" style="max-width:100%;"></canvas>
                            </div>
                            <button id="btn-imprimir" style="display:block; width:100%; margin-top:10px; background:#0D1B2A; color:#FFFFFF; border:3.5px solid #8C6D4F; border-radius:24px; padding:12px 6px; font-size:18px; font-weight:700; cursor:pointer;">
                                🖨️ Imprimir
                            </button>
                        </div>
                        <div id="area-impressao" style="display:none;"></div>

                        <style>
                            @media print {{
                                #visualizador-pdf-conteudo-normal {{ display: none !important; }}
                                #area-impressao {{ display: block !important; }}
                                #area-impressao canvas {{ width: 100%; page-break-after: always; }}
                            }}
                        </style>

                        <script src="https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js"></script>
                        <script>
                            pdfjsLib.GlobalWorkerOptions.workerSrc = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js';

                            var b64Dados = "{b64_pdf}";
                            var bruto = atob(b64Dados);
                            var bytesArray = new Uint8Array(bruto.length);
                            for (var i = 0; i < bruto.length; i++) {{ bytesArray[i] = bruto.charCodeAt(i); }}

                            var pdfDoc = null;
                            var paginaAtual = 1;

                            function renderizarPagina(num) {{
                                pdfDoc.getPage(num).then(function(page) {{
                                    var viewport = page.getViewport({{scale: 1.4}});
                                    var canvas = document.getElementById('canvas-pdf');
                                    var ctx = canvas.getContext('2d');
                                    canvas.width = viewport.width;
                                    canvas.height = viewport.height;
                                    page.render({{canvasContext: ctx, viewport: viewport}});
                                    document.getElementById('indicador-pagina').textContent = 'Página ' + num + ' de ' + pdfDoc.numPages;
                                }});
                            }}

                            pdfjsLib.getDocument({{data: bytesArray}}).promise.then(function(doc) {{
                                pdfDoc = doc;
                                renderizarPagina(1);

                                try {{
                                    if (window.frameElement) {{
                                        window.frameElement.scrollIntoView({{behavior: "smooth", block: "end"}});
                                    }}
                                }} catch (e) {{
                                    console.log("[SCROLL-PDF-DEBUG] erro:", e);
                                }}
                            }});

                            document.getElementById('btn-anterior').addEventListener('click', function() {{
                                if (!pdfDoc || paginaAtual <= 1) return;
                                paginaAtual--;
                                renderizarPagina(paginaAtual);
                            }});
                            document.getElementById('btn-proxima').addEventListener('click', function() {{
                                if (!pdfDoc || paginaAtual >= pdfDoc.numPages) return;
                                paginaAtual++;
                                renderizarPagina(paginaAtual);
                            }});

                            document.getElementById('btn-imprimir').addEventListener('click', function() {{
                                if (!pdfDoc) return;
                                var areaImpressao = document.getElementById('area-impressao');
                                areaImpressao.innerHTML = '';
                                var promessas = [];
                                for (var n = 1; n <= pdfDoc.numPages; n++) {{
                                    (function(numPagina) {{
                                        var p = pdfDoc.getPage(numPagina).then(function(page) {{
                                            var viewport = page.getViewport({{scale: 2}});
                                            var canvasImpressao = document.createElement('canvas');
                                            canvasImpressao.width = viewport.width;
                                            canvasImpressao.height = viewport.height;
                                            var ctx = canvasImpressao.getContext('2d');
                                            areaImpressao.appendChild(canvasImpressao);
                                            return page.render({{canvasContext: ctx, viewport: viewport}}).promise;
                                        }});
                                        promessas.push(p);
                                    }})(n);
                                }}
                                Promise.all(promessas).then(function() {{
                                    window.print();
                                }});
                            }});
                        </script>
                    """, height=750)

                    # Download pelo componente nativo do Streamlit (o servidor entrega o arquivo),
                    # em vez de JavaScript dentro do iframe do visualizador — o iframe pode bloquear
                    # downloads dependendo da versão do Streamlit/navegador/celular.
                    # on_click="ignore" evita o rerun (que faria o relatório sumir da tela); em
                    # versões antigas do Streamlit que não aceitam esse parâmetro, cai no padrão.
                    parametros_download = dict(
                        label="⬇️ Baixar PDF",
                        data=pdf_bytes,
                        file_name="Intencoes_da_Santa_Missa.pdf",
                        mime="application/pdf",
                        key="baixar_pdf_intencoes",
                    )
                    try:
                        st.download_button(on_click="ignore", **parametros_download)
                    except TypeError:
                        st.download_button(**parametros_download)

                    # --- Exportação para apresentação (.pptx), um slide por categoria ---
                    from pptx import Presentation
                    from pptx.util import Inches, Pt
                    from pptx.dml.color import RGBColor
                    import io

                    prs = Presentation()
                    prs.slide_width = Inches(13.333)
                    prs.slide_height = Inches(7.5)
                    layout_em_branco = prs.slide_layouts[6]

                    COR_FUNDO = RGBColor(0xFE, 0xFA, 0xE0)
                    COR_TITULO = RGBColor(0x5C, 0x3A, 0x21)
                    COR_TEXTO = RGBColor(0x3D, 0x26, 0x12)

                    ordem_slides_pptx = [
                        "Pelas Almas",
                        "Falecido(a) Hoje",
                        "Sétimo Dia",
                        "Aniversário Natalício",
                        "Bodas",
                        "Intenções pela Saúde",
                    ]
                    MAX_LINHAS_POR_SLIDE = 12  # estimativa segura para caber na caixa de corpo do slide

                    def criar_slide_categoria(titulo, linhas_bloco):
                        slide = prs.slides.add_slide(layout_em_branco)
                        slide.background.fill.solid()
                        slide.background.fill.fore_color.rgb = COR_FUNDO

                        caixa_titulo = slide.shapes.add_textbox(Inches(0.6), Inches(0.4), Inches(12.1), Inches(1.2))
                        tf_titulo = caixa_titulo.text_frame
                        tf_titulo.text = titulo
                        tf_titulo.paragraphs[0].font.size = Pt(40)
                        tf_titulo.paragraphs[0].font.bold = True
                        tf_titulo.paragraphs[0].font.color.rgb = COR_TITULO

                        caixa_corpo = slide.shapes.add_textbox(Inches(0.8), Inches(1.8), Inches(11.7), Inches(5.2))
                        tf_corpo = caixa_corpo.text_frame
                        tf_corpo.word_wrap = True

                        tf_corpo.text = linhas_bloco[0]
                        tf_corpo.paragraphs[0].font.size = Pt(24)
                        tf_corpo.paragraphs[0].font.color.rgb = COR_TEXTO
                        for linha_texto in linhas_bloco[1:]:
                            p_linha = tf_corpo.add_paragraph()
                            p_linha.text = linha_texto
                            p_linha.font.size = Pt(24)
                            p_linha.font.color.rgb = COR_TEXTO

                    for titulo_categoria in ordem_slides_pptx:
                        coluna = mapa_categorias.get(titulo_categoria, titulo_categoria)

                        # Mesma coleta (já sem duplicados) usada no PDF, pra manter os dois
                        # relatórios consistentes entre si.
                        linhas_categoria = coletar_linhas(coluna)

                        if not linhas_categoria:
                            continue

                        blocos = [linhas_categoria[i:i + MAX_LINHAS_POR_SLIDE] for i in range(0, len(linhas_categoria), MAX_LINHAS_POR_SLIDE)]
                        for indice_bloco, bloco in enumerate(blocos):
                            titulo_slide = titulo_categoria
                            criar_slide_categoria(titulo_slide, bloco)

                    pptx_buffer = io.BytesIO()
                    prs.save(pptx_buffer)
                    b64_pptx = base64.b64encode(pptx_buffer.getvalue()).decode('utf-8')

                    nome_arquivo_pptx = f"intenções_missa{dia_raw.replace('/', '')}_{horario_raw.replace(':', 'h')}.pptx"

                    st.markdown(f"""
                        <a href="data:application/vnd.openxmlformats-officedocument.presentationml.presentation;base64,{b64_pptx}" download="{nome_arquivo_pptx}"
                           style="display:block; text-align:center; background:#0D1B2A; color:#FFFFFF; border:3.5px solid #8C6D4F;
                                  border-radius:24px; padding:12px 6px; font-size:18px; font-weight:700; text-decoration:none;
                                  margin-top:10px; font-family:sans-serif;">
                            🖥️ Baixar Apresentação (PPTX)
                        </a>
                    """, unsafe_allow_html=True)
                    st.caption("Um slide por categoria de intenção, já mesclando todos os envios encontrados.")
    except Exception as e:
        st.error(f"Erro ao acessar a aba de respostas: {e}")