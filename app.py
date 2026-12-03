import streamlit as st
from pathlib import Path
import sqlite3
import os
import json
from datetime import date
from unicodedata import normalize
from dotenv import load_dotenv

# set_page_config deve ser a primeira chamada Streamlit
st.set_page_config(page_title="Hinos", layout="wide")

try:
    from streamlit_sortables import sort_items
    SORTABLE_AVAILABLE = True
except ImportError:
    SORTABLE_AVAILABLE = False

# -----------------------------
# Credenciais Supabase
# -----------------------------
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL") or st.secrets.get("SUPABASE_URL", "")
SUPABASE_KEY = os.getenv("SUPABASE_SECRET_KEY") or st.secrets.get("SUPABASE_SECRET_KEY", "")

from supabase import create_client
supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)

# -----------------------------
# Supabase table setup (run once in Supabase SQL editor):
# -- CREATE TABLE listas_geradas (
# --   id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
# --   created_at TIMESTAMPTZ DEFAULT now(),
# --   canticos TEXT NOT NULL
# -- );
# -- ALTER TABLE listas_geradas ENABLE ROW LEVEL SECURITY;
# -- CREATE POLICY "public access" ON listas_geradas FOR ALL USING (true) WITH CHECK (true);
# -----------------------------

HINOS_DIR = Path("hinos")
DB_PATH = "hinos.db"

# -----------------------------
# Banco de dados
# -----------------------------

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS hinos (
            nome TEXT PRIMARY KEY,
            contador INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()


def incrementar_contador(nome):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO hinos (nome, contador) VALUES (?, 0)", (nome,))
    c.execute("UPDATE hinos SET contador = contador + 1 WHERE nome = ?", (nome,))
    conn.commit()
    conn.close()


def carregar_contadores():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT nome, contador FROM hinos")
    dados = dict(c.fetchall())
    conn.close()
    return dados

init_db()

# -----------------------------
# Funções
# -----------------------------

def chave_ordenacao(texto):
    return ''.join(
        c for c in normalize('NFD', texto.lower())
        if ord(c) < 128
    )

def carregar_hinos():
    hinos = {}
    if not HINOS_DIR.exists():
        return hinos

    for arquivo in sorted(HINOS_DIR.glob("*.txt"), key=lambda p: chave_ordenacao(p.stem)):
        try:
            with open(arquivo, "r", encoding="utf-8") as f:
                conteudo = f.read()
        except UnicodeDecodeError:
            with open(arquivo, "r", encoding="latin-1") as f:
                conteudo = f.read()
        hinos[arquivo.stem] = conteudo
    return hinos


def toggle_hino(nome):
    marcado = st.session_state.get(f"chk_{nome}", False)

    if marcado:
        if nome not in st.session_state.ordem:
            st.session_state.ordem.append(nome)
    else:
        if nome in st.session_state.ordem:
            st.session_state.ordem.remove(nome)


def carregar_listas():
    try:
        res = supabase_client.table("listas_geradas").select("*").order("created_at", desc=True).execute()
        return res.data
    except Exception as e:
        st.warning(f"Não foi possível carregar listas do Supabase: {e}")
        return []

# -----------------------------
# Estado
# -----------------------------

if "ordem" not in st.session_state:
    st.session_state.ordem = []

# -----------------------------
# Carregamento
# -----------------------------

hinos = carregar_hinos()
contadores = carregar_contadores()

# -----------------------------
# MODO NORMAL
# -----------------------------

st.title("📖 Gerador de Hinos")

busca = st.text_input("🔍 Buscar hino...")

hinos_filtrados = {
    nome: conteudo for nome, conteudo in hinos.items()
    if busca.lower() in nome.lower()
}

st.subheader("Selecione os hinos")
st.text("Os hinos serão mostrados na ordem em que forem selecionados (clicados).\n" \
"Basta escolher os hinos desejados, rolar a página e clicar no botão 'Gerar'\n" \
"A ordem poderá ser reajustada na sessão 'Ajustar ordem (opcional), logo acima do botão 'Gerar'.\n" \
"Os hinos serão gerados logo abaixo dos botões 'Gerar' e 'Limpar'.")

# 3 colunas
colunas = st.columns(3)
nomes = list(hinos_filtrados.keys())

for i, nome in enumerate(nomes):
    col = colunas[i % 3]

    # Inicializa a chave no session_state se ainda não existir
    if f"chk_{nome}" not in st.session_state:
        st.session_state[f"chk_{nome}"] = nome in st.session_state.ordem

    with col:
        st.checkbox(
            f"{nome}",
            key=f"chk_{nome}",
            on_change=toggle_hino,
            args=(nome,)
        )

# -----------------------------
# Ordenação
# -----------------------------

st.subheader("Ajustar ordem (opcional)")

if st.session_state.ordem:
    if SORTABLE_AVAILABLE:
        nova_ordem = sort_items(st.session_state.ordem)
        st.session_state.ordem = nova_ordem
    else:
        st.caption("Arraste para reordenar (requer streamlit-sortables). Ordem atual:")
        for i, nome in enumerate(st.session_state.ordem, start=1):
            col_num, col_nome, col_up, col_down = st.columns([0.5, 6, 0.5, 0.5])
            col_num.write(f"**{i}.**")
            col_nome.write(nome)
            if i > 1 and col_up.button("▲", key=f"up_{i}_{nome}"):
                st.session_state.ordem[i-2], st.session_state.ordem[i-1] = st.session_state.ordem[i-1], st.session_state.ordem[i-2]
                st.rerun()
            if i < len(st.session_state.ordem) and col_down.button("▼", key=f"down_{i}_{nome}"):
                st.session_state.ordem[i-1], st.session_state.ordem[i] = st.session_state.ordem[i], st.session_state.ordem[i-1]
                st.rerun()
else:
    st.caption("Nenhum hino selecionado.")

# -----------------------------
# Ações
# -----------------------------

col1 = st.columns(1)[0]

with col1:
    gerar = st.button("🎤 Gerar")

if gerar and st.session_state.ordem:
    for nome in st.session_state.ordem:
        incrementar_contador(nome)
    try:
        # Só insere se a lista for diferente da mais recente já salva
        res = supabase_client.table("listas_geradas").select("canticos").order("created_at", desc=True).limit(1).execute()
        ultima_lista = json.loads(res.data[0]["canticos"]) if res.data else None
        if st.session_state.ordem != ultima_lista:
            supabase_client.table("listas_geradas").insert({"canticos": json.dumps(st.session_state.ordem)}).execute()
    except Exception as e:
        st.warning(f"Não foi possível salvar a lista no Supabase: {e}")

if st.button("🧹 Limpar"):
    st.session_state.ordem = []
    for k in list(st.session_state.keys()):
        if k.startswith("chk_"):
            del st.session_state[k]
    st.rerun()

# -----------------------------
# Preview
# -----------------------------

if gerar:
    if not st.session_state.ordem:
        st.error("⚠️ Nenhum hino selecionado")
    else:
        st.divider()
        st.header(f"📅 {date.today().strftime('%d/%m/%Y')}")
        st.header(f"")

        for idx, nome in enumerate(st.session_state.ordem, start=1):
            import re
            # Colapsa múltiplas linhas em branco em uma única quebra
            conteudo = re.sub(r'\n{2,}', '\n', hinos[nome].strip()).upper().replace("\n", "<br>")

            st.markdown(f"""
            <div style='font-size:32px; line-height:1.6;'>
                <!--<b>{idx}. {nome}</b><br><br>-->
                <b>{conteudo}</b>
            </div>
            <br><br><hr><br>
            """, unsafe_allow_html=True)

# -----------------------------
# Listas geradas
# -----------------------------

st.subheader("📋 Listas geradas")
listas = carregar_listas()

if not listas:
    st.caption("Nenhuma lista gerada ainda.")
else:
    from datetime import datetime

    ITENS_POR_PAGINA = 10

    linhas = []
    for item in listas:
        try:
            from datetime import timezone, timedelta
            tz_brasilia = timezone(timedelta(hours=-3))
            dt = datetime.fromisoformat(item["created_at"].replace("Z", "+00:00"))
            dt_local = dt.astimezone(tz_brasilia)
            dt_formatada = dt_local.strftime("%d/%m/%Y %H:%M")
        except Exception:
            dt_formatada = item["created_at"]
        canticos_lista = json.loads(item["canticos"])
        linhas.append({
            "Data/Hora": dt_formatada,
            "Cânticos escolhidos": ", ".join(canticos_lista),
            "_canticos_raw": item["canticos"]
        })

    total_paginas = max(1, (len(linhas) + ITENS_POR_PAGINA - 1) // ITENS_POR_PAGINA)

    if "pagina_listas" not in st.session_state:
        st.session_state["pagina_listas"] = 1

    pagina_atual = st.session_state["pagina_listas"]
    inicio = (pagina_atual - 1) * ITENS_POR_PAGINA
    fim = inicio + ITENS_POR_PAGINA
    linhas_pagina = linhas[inicio:fim]

    opcoes = ["(nenhuma)"] + [f"{l['Data/Hora']} — {l['Cânticos escolhidos']}" for l in linhas_pagina]

    # Guarda as linhas no session_state para o callback acessar
    st.session_state["_linhas_listas"] = linhas_pagina
    st.session_state["_opcoes_listas"] = opcoes

    def carregar_lista_selecionada():
        escolha = st.session_state.get("lista_selecionada")
        if not escolha or escolha == "(nenhuma)":
            return
        ops = st.session_state.get("_opcoes_listas", [])
        lns = st.session_state.get("_linhas_listas", [])
        if escolha not in ops:
            return
        idx_sel = ops.index(escolha) - 1
        canticos_carregados = json.loads(lns[idx_sel]["_canticos_raw"])
        # Desmarca todos os hinos atualmente selecionados
        for k in list(st.session_state.keys()):
            if k.startswith("chk_"):
                st.session_state[k] = False
        st.session_state.ordem = []
        # Marca apenas os hinos da lista carregada
        st.session_state.ordem = canticos_carregados
        for nome in canticos_carregados:
            st.session_state[f"chk_{nome}"] = True
        # Reseta o radio para "(nenhuma)" após carregar
        st.session_state["lista_selecionada"] = "(nenhuma)"

    st.radio(
        "Clique em uma lista para carregá-la e depois clique em 'Gerar'.",
        opcoes,
        index=0,
        key="lista_selecionada",
        on_change=carregar_lista_selecionada,
    )

    # Paginação
    if total_paginas > 1:
        col_ant, col_info, col_prox = st.columns([1, 2, 1])
        with col_ant:
            if st.button("◀ Anterior", disabled=(pagina_atual <= 1)):
                st.session_state["pagina_listas"] -= 1
                st.rerun()
        with col_info:
            st.caption(f"Página {pagina_atual} de {total_paginas} ({len(linhas)} listas no total)")
        with col_prox:
            if st.button("Próxima ▶", disabled=(pagina_atual >= total_paginas)):
                st.session_state["pagina_listas"] += 1
                st.rerun()
