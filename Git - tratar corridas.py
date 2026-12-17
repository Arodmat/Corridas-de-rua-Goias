import argparse
import datetime as dt
import math
import os
import re
import unicodedata

import pandas as pd


PASTA_CORRIDAS = os.path.dirname(os.path.abspath(__file__))

def _ler_conexao(pasta):
    caminho = os.path.join(pasta, "conexao.txt")
    if os.path.exists(caminho):
        with open(caminho, encoding="utf-8-sig") as f:
            for linha in f:
                linha = linha.strip()
                if linha and not linha.startswith("#"):
                    return linha
    return None


PG_URL = _ler_conexao(PASTA_CORRIDAS) or "postgresql://usuario:senha@localhost:5432/SEU_BANCO"
ESQUEMA = "corridas"

SALVAR_EXCEL = True

PASTA_CHIP = "Chip Brasil"
PASTA_SPORT = "Sport Timer"

COLS_CHIP = ["Pos", "Num", "Nome", "Equipe", "Sx", "Cat", "Pos_categoria", "Categoria",
             "Tempo_Oficial", "Tempo_Bruto", "Vel_Media", "Id_corrida", "Distancia"]
COLS_SPORT = ["Pos", "Nome", "Sx", "Cidade", "Num", "Tempo_Oficial", "Equipe", "Cat",
              "Categoria", "Id_corrida", "Distancia"]

EQUIPES_VAZIAS = {
    "NAO", "SEM EQUIPE", "-",
    "AVULSO", "AVULSA", "NENHUMA", "NENHUM", "NAO TENHO", "NAO TEM", "NAO POSSUO",
    "SEM", "INDIVIDUAL", "L", "EQUIPE",
}

ARQUIVO_EQUIPES = "Equipes - padronizacao.xlsx"
SEM_EQUIPE = "Sem Equipe"

CORRIDAS_SEM_PACE = {1}

PARTICULAS = {"de", "da", "das", "do", "dos", "di", "e"}

UFS = {"AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA",
       "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO"}


def _na(v):
    return v is None or (isinstance(v, float) and math.isnan(v)) or v is pd.NA or v is pd.NaT


def limpar_espacos(v):
    if _na(v):
        return None
    v = re.sub(r"\s+", " ", str(v).replace("\xa0", " ")).strip()
    return v or None


def sem_acento(v):
    if _na(v):
        return None
    return "".join(c for c in unicodedata.normalize("NFD", v) if unicodedata.category(c) != "Mn")


def so_letras_basicas(v, extras=" '-"):
    if _na(v):
        return None
    permitidos = set(" " + extras)
    v = "".join(c for c in v if ("a" <= c.lower() <= "z") or c.isdigit() or c in permitidos)
    return re.sub(r"\s+", " ", v).strip() or None


def nome_atleta(v):
    return nome_proprio(so_letras_basicas(sem_acento(v), " '-."))


def nome_proprio(v):
    if _na(v):
        return None
    v = v.lower()
    v = re.sub(r"(^|[\s\-'’/(.])(\w)", lambda m: m.group(1) + m.group(2).upper(), v)
    palavras = v.split(" ")
    for i, p in enumerate(palavras):
        if i > 0 and p.lower() in PARTICULAS:
            palavras[i] = p.lower()
    return " ".join(palavras)


def equipe_vazia(v):
    if _na(v):
        return True
    if re.fullmatch(r"[\W_]+", v):
        return True
    chave = sem_acento(v).upper().strip(" .!")
    return chave in EQUIPES_VAZIAS


_LIXO_BORDA = r"[\s@#\-–—*?/|\\\"'.,_:;!¿¡~^`´+=<>()\[\]{}]"


def chave_equipe(v):
    return re.sub(r"[^a-z0-9]+", " ", sem_acento(str(v)).lower()).strip()


def _limpar_bordas(v):
    v = "".join(c for c in v if unicodedata.category(c)[0] != "S" or c in "+&")
    v = re.sub(rf"^{_LIXO_BORDA}+", "", v)
    v = re.sub(rf"{_LIXO_BORDA}+$", "", v)
    return re.sub(r"\s+", " ", v).strip()


def _tirar_prefixos(v, cidades):
    v = re.sub(r"^sim\b[\s,.!?:;]*(?=\S)", "", v, flags=re.I)
    m = re.match(r"^(.+?)\s*-\s*-[\s-]*(.+)$", v)
    if m:
        return m.group(2)
    m = re.match(r"^(.+?)\s+-\s*(.+)$", v)
    if m and chave_equipe(m.group(1)) in cidades:
        resto = re.sub(r"^(go|g|mg|m|mt|ms|df|to|sp)\b\s*", "", m.group(2), flags=re.I)
        return resto
    return v


def partes_equipe(v, cidades=frozenset()):
    if _na(v):
        return []
    v = limpar_espacos(str(v)) or ""
    v = _tirar_prefixos(_limpar_bordas(v), cidades)
    v = _limpar_bordas(v)
    if not v:
        return []
    pedacos = [_limpar_bordas(p) for p in re.split(r"/+", v)]
    pedacos = [p for p in pedacos if p]
    if len(pedacos) > 1 and any(len(re.sub(r"[^A-Za-zÀ-ÿ]", "", p)) < 2 for p in pedacos):
        pedacos = [v]
    saida = []
    for p in pedacos:
        p = nome_proprio(so_letras_basicas(sem_acento(p), "&'.-"))
        if p and p not in saida:
            saida.append(p)
    return saida


def carregar_padronizacao(pasta):
    caminho = os.path.join(pasta, ARQUIVO_EQUIPES)
    if not os.path.exists(caminho):
        print(f"  (sem {ARQUIVO_EQUIPES}: equipes só limpas, sem juntar variações)")
        return {}
    df = pd.read_excel(caminho, sheet_name=0, dtype=str, keep_default_na=False, na_values=[""])
    df.columns = [chave_equipe(c) for c in df.columns]
    if "variante" not in df.columns or "nome certo" not in df.columns:
        raise SystemExit(f"{ARQUIVO_EQUIPES} precisa das colunas 'Variante' e 'Nome certo'.")
    mapa = {}
    for var, certo in zip(df["variante"], df["nome certo"]):
        if _na(var):
            continue
        certo = None if _na(certo) or chave_equipe(certo) in ("", "vazio", chave_equipe(SEM_EQUIPE)) else \
            nome_proprio(sem_acento(limpar_espacos(certo)))
        mapa[chave_equipe(var)] = certo
    for k in list(mapa):
        certo, passos = mapa[k], 0
        while certo is not None and chave_equipe(certo) in mapa and passos < 10:
            prox = mapa[chave_equipe(certo)]
            if prox is not None and chave_equipe(prox) == chave_equipe(certo):
                break
            certo, passos = prox, passos + 1
        mapa[k] = certo
    print(f"  padronização de equipes: {len(mapa)} variantes")
    return mapa


def cidades_conhecidas(sport, nomes):
    c = set(sport.loc[sport["uf"].notna(), "cidade"].dropna().map(chave_equipe)) | \
        set(nomes["cidade"].dropna().map(chave_equipe))
    return frozenset(x for x in c if len(x) >= 4)


def padronizar_equipe(v, cidades, mapa):
    finais = []
    for p in partes_equipe(v, cidades):
        k = chave_equipe(p)
        if k in mapa:
            p = mapa[k]
        if p is None:
            continue
        for q in str(p).split("/"):
            q = re.sub(r"\s+", " ", q).strip()
            if not q or equipe_vazia(q) or not re.search(r"[A-Za-z]{2}", q):
                continue
            if chave_equipe(q) not in {chave_equipe(f) for f in finais}:
                finais.append(q)
    return " / ".join(finais) if finais else SEM_EQUIPE


def para_tempo(v):
    if _na(v):
        return None
    m = re.fullmatch(r"(\d+):(\d{1,2}):(\d{1,2})(?:[.,](\d+))?", v)
    if not m:
        return None
    h, mi, s, frac = m.groups()
    micro = int((frac or "0").ljust(6, "0")[:6])
    return dt.timedelta(hours=int(h), minutes=int(mi), seconds=int(s), microseconds=micro)


def para_pace(v):
    if _na(v):
        return None
    if re.fullmatch(r"\d{1,2}:\d{2}", v):
        mi, s = map(int, v.split(":"))
        seg = mi * 60 + s
    elif re.fullmatch(r"\d+,\d+", v):
        kmh = float(v.replace(",", "."))
        seg = 3600 / kmh if kmh else 0
    else:
        return None
    if seg <= 0:
        return None
    return dt.timedelta(seconds=round(seg))


def para_int(v):
    if _na(v):
        return None
    v = v.replace(" ", "")
    return int(v) if re.fullmatch(r"\d+", v) else None


def para_decimal(v):
    if _na(v):
        return None
    v = v.replace(",", ".")
    return float(v) if re.fullmatch(r"\d+(\.\d+)?", v) else None


def limpar_pos(v):
    if _na(v):
        return None
    v = v.rstrip(".").strip()
    return v if re.search(r"\d", v) else None


def separar_cidade_uf(v):
    if _na(v):
        return None, None
    v = sem_acento(v)
    m = re.fullmatch(r"(.*?)[\s\-]*-\s*([A-Za-z]{2})", v)
    if m:
        cidade, uf = m.group(1).strip(" -"), m.group(2).upper()
        if uf not in UFS:
            uf = None
    else:
        cidade, uf = v.strip(" -"), None
    return nome_proprio(cidade) if cidade else None, uf


FAIXAS_PADRAO = [
    (None, 17, "Até 17"),
    (18, 29, "18-29"),
    (30, 39, "30-39"),
    (40, 49, "40-49"),
    (50, 59, "50-59"),
    (60, 69, "60-69"),
    (70, None, "70+"),
]


def _sem_acento(v):
    return "".join(c for c in unicodedata.normalize("NFD", v) if unicodedata.category(c) != "Mn")


def _faixa_que_contem(idade):
    for lo, hi, rot in FAIXAS_PADRAO:
        if (lo is None or idade >= lo) and (hi is None or idade <= hi):
            return lo, hi, rot
    return None


def faixa_padrao(idade_min, idade_max):
    if idade_min is not None and idade_max is not None:
        alvo = (idade_min + idade_max) / 2
    elif idade_min is not None:
        alvo = idade_min
    elif idade_max is not None:
        alvo = idade_max
    else:
        return None, None
    f = None
    for lo, hi, rot in FAIXAS_PADRAO:
        if (lo is None or alvo >= lo - 0.5) and (hi is None or alvo < hi + 0.5):
            f = (lo, hi, rot)
            break
    if f is None:
        return None, None
    lo, hi, rot = f
    cabe_baixo = lo is None or (idade_min is not None and idade_min >= lo)
    cabe_cima = hi is None or (idade_max is not None and idade_max <= hi)
    return rot, bool(cabe_baixo and cabe_cima)


def sexo_da_categoria(u):
    if re.search(r"FEMININ|\bFEM\b|VFEM", u):
        return "Feminino"
    if re.search(r"MASCULIN|\bMASC?\b|VMAS", u):
        return "Masculino"
    m = (re.match(r"^([FM])(?=[^A-Z]|A\d|$)", u)
         or re.search(r"VENC\.?\s*G([FM])\b", u)
         or re.search(r"\s([FM])$", u)
         or re.search(r"\d([FM])$", u))
    if m:
        return "Feminino" if m.group(1) == "F" else "Masculino"
    return None


def analisar_categoria(cat):
    r = dict(tipo_cat=None, faixa_etaria=None, idade_min=None, idade_max=None,
             faixa_padrao=None, faixa_exata=None, sexo=None, caminhada=False)
    if cat is None:
        return r
    u = _sem_acento(cat).upper().strip()
    r["sexo"] = sexo_da_categoria(u)

    if "CAMINHADA" in u:
        r["tipo_cat"], r["caminhada"] = "Caminhada", True
        return r
    if "PCD" in u:
        r["tipo_cat"] = "PCD"
        return r
    m = re.fullmatch(r"\d+\s*K?([FM])", u)
    if m:
        r["tipo_cat"] = "Geral"
        r["sexo"] = "Feminino" if m.group(1) == "F" else "Masculino"
        return r
    if re.search(r"VENC|\bPOD|^V(MAS|FEM)$|\bTOP\s*\d", u):
        r["tipo_cat"] = "Vencedores"
        return r

    s = re.sub(r"(?<![\d/])\d+(?:[.,]\d+)?\s*KM?\b", " ", u)

    lo = hi = None
    m = re.search(r"(?<!\d)(\d{1,2})\s*(?:A|/|-|AO|ATE)\s*(\d{1,2})(?!\d)", s)
    if m and int(m.group(1)) < int(m.group(2)):
        lo, hi = int(m.group(1)), int(m.group(2))
        if hi >= 90:
            hi = None
    else:
        m_mais = (re.search(r"(?<!\d)(\d{2})\s*\+", s)
                  or re.search(r"(?<!\d)(\d{2})\s*(?:ANOS)?\s*(?:OU|E)\s*MAIS", s)
                  or re.search(r"(?:ACIMA\s*(?:DE)?|OVER)\s*(\d{2})", s)
                  or re.search(r"(?<!\d)(\d{2})\s*(?:ANOS)?\s*(?:OU\s*)?ACIMA", s))
        m_ate = re.search(r"ATE\s*(\d{1,2})(?!\d)", s)
        if m_mais:
            lo = int(m_mais.group(1))
        elif m_ate:
            hi = int(m_ate.group(1))

    if lo is not None or hi is not None:
        r["tipo_cat"] = "Faixa etária"
        r["idade_min"], r["idade_max"] = lo, hi
        if lo is not None and hi is not None:
            r["faixa_etaria"] = f"{lo}-{hi}"
        elif lo is not None:
            r["faixa_etaria"] = f"{lo}+"
        else:
            r["faixa_etaria"] = f"Até {hi}"
        r["faixa_padrao"], r["faixa_exata"] = faixa_padrao(lo, hi)
        return r

    resto = re.sub(r"\b(FEMININ[AO]|MASCULIN[AO]|FEM|MASC?|GERAL|F|M)\b", " ", s)
    if not re.sub(r"[\W_]+", "", resto):
        r["tipo_cat"] = "Geral"
    else:
        r["tipo_cat"] = "Outra"
    return r


def colunas_categoria(df_out):
    a = df_out["cat"].map(lambda v: analisar_categoria(None if _na(v) else v))
    novas = {
        "tipo_cat": a.map(lambda r: r["tipo_cat"]),
        "faixa_etaria": a.map(lambda r: r["faixa_etaria"]),
        "idade_min": a.map(lambda r: r["idade_min"]).astype("Int64"),
        "idade_max": a.map(lambda r: r["idade_max"]).astype("Int64"),
        "faixa_padrao": a.map(lambda r: r["faixa_padrao"]),
        "faixa_exata": a.map(lambda r: r["faixa_exata"]).astype("boolean"),
    }
    pos = list(df_out.columns).index("cat") + 1
    for i, (nome, serie) in enumerate(novas.items()):
        df_out.insert(pos + i, nome, serie)
    sexo_cat = a.map(lambda r: r["sexo"])
    vazio = df_out["sx"].map(_na)
    df_out.loc[vazio, "sx"] = sexo_cat[vazio]
    print(f"  sexo preenchido pela categoria: {int((vazio & sexo_cat.notna()).sum())} linhas")
    return a.map(lambda r: r["caminhada"])


def chave_coluna(c):
    return re.sub(r"\s", "", str(c)).lower()


def unir_abas(caminho, colunas):
    mapa = {chave_coluna(c): c for c in colunas}
    abas = pd.read_excel(caminho, sheet_name=None, dtype=object, header=0)
    partes = []
    for nome_aba, df in abas.items():
        novos = []
        for i, c in enumerate(df.columns):
            k = chave_coluna(c)
            if k in mapa:
                novos.append(mapa[k])
            elif k.startswith("unnamed") and i < len(colunas) and colunas[i] not in novos:
                novos.append(colunas[i])
            else:
                novos.append(str(c).strip())
        df.columns = novos
        df = df.dropna(axis=1, how="all")
        df = df.dropna(axis=0, how="all")
        partes.append(df)
        extras = [c for c in df.columns if c not in colunas]
        if extras:
            print(f"  aba '{nome_aba}': colunas extras mantidas {extras}")
    df = pd.concat(partes, ignore_index=True)
    ordem = colunas + [c for c in df.columns if c not in colunas]
    df = df.reindex(columns=ordem)
    for c in df.columns:
        df[c] = df[c].map(limpar_espacos)
    print(f"  {len(abas)} abas, {len(df)} linhas")
    return df


def arquivos_xlsx(pasta):
    if not os.path.isdir(pasta):
        raise SystemExit(f"Pasta não encontrada: {pasta}")
    arqs = sorted(os.path.join(pasta, f) for f in os.listdir(pasta)
                  if f.lower().endswith(".xlsx") and not f.startswith("~$"))
    if not arqs:
        raise SystemExit(f"Nenhum .xlsx em: {pasta}")
    return arqs


def achar_nome_das_corridas(pasta):
    for f in sorted(os.listdir(pasta)):
        chave = sem_acento(f).lower().replace("_", " ")
        if f.lower().endswith(".xlsx") and not f.startswith("~$") and "nome das corridas" in chave:
            return os.path.join(pasta, f)
    raise SystemExit(f"Não achei 'Nome das corridas.xlsx' em: {pasta}")


def unir_arquivos(caminhos, colunas):
    partes = []
    for c in caminhos:
        print(f"  arquivo {os.path.basename(c)}")
        partes.append(unir_abas(c, colunas))
    df = pd.concat(partes, ignore_index=True)
    ordem = colunas + [c for c in df.columns if c not in colunas]
    return df.reindex(columns=ordem)


def marcar_desclassificado(out):
    dist = pd.to_numeric(out["distancia"], errors="coerce").fillna(0)
    dq = out["pos"].astype("string").fillna("").str.strip().eq("0") & dist.eq(0)
    return dq.map({True: "SIM", False: "NÃO"})


def tratar_chip(caminhos):
    print("Chip Brasil")
    df = unir_arquivos(caminhos, COLS_CHIP)
    out = pd.DataFrame({
        "pos": df["Pos"].map(limpar_pos),
        "num": df["Num"],
        "nome": df["Nome"].map(nome_atleta),
        "equipe": df["Equipe"],
        "sx": df["Sx"],
        "cat": df["Cat"],
        "pos_categoria": df["Pos_categoria"].map(para_int).astype("Int64"),
        "categoria": df["Categoria"],
        "tempo_oficial": df["Tempo_Oficial"].map(para_tempo),
        "tempo_bruto": df["Tempo_Bruto"].map(para_tempo),
        "pace_medio": df["Vel_Media"].map(para_pace),
        "id_corrida": df["Id_corrida"].map(para_int).astype("Int64"),
        "distancia": df["Distancia"].map(para_decimal),
    })

    def completar_pace(r):
        if r.id_corrida in CORRIDAS_SEM_PACE:
            return None
        if not _na(r.pace_medio):
            return r.pace_medio
        if _na(r.tempo_oficial) or _na(r.distancia) or r.distancia <= 0:
            return None
        return dt.timedelta(seconds=round(r.tempo_oficial.total_seconds() / r.distancia))
    out["pace_medio"] = [completar_pace(r) for r in out.itertuples()]

    caminhada_cat = colunas_categoria(out)
    caminhada_col = df["Caminhada"].map(lambda v: not _na(v)) if "Caminhada" in df.columns else False
    out["caminhada"] = (caminhada_cat | caminhada_col).map(lambda b: "Sim" if b else None)
    out["desclassificado"] = marcar_desclassificado(out)
    return out


def tratar_sport(caminhos):
    print("Sport Timer")
    df = unir_arquivos(caminhos, COLS_SPORT)
    cid_uf = df["Cidade"].map(separar_cidade_uf)
    out = pd.DataFrame({
        "pos": df["Pos"].map(limpar_pos),
        "nome": df["Nome"].map(nome_atleta),
        "sx": df["Sx"],
        "cidade": cid_uf.map(lambda t: t[0]),
        "uf": cid_uf.map(lambda t: t[1]),
        "num": df["Num"],
        "tempo_oficial": df["Tempo_Oficial"].map(para_tempo),
        "equipe": df["Equipe"],
        "cat": df["Cat"],
        "categoria": df["Categoria"],
        "id_corrida": df["Id_corrida"].map(para_int).astype("Int64"),
        "distancia": df["Distancia"].map(para_decimal),
    })
    caminhada_cat = colunas_categoria(out)
    out["caminhada"] = caminhada_cat.map(lambda b: "Sim" if b else None)
    out["desclassificado"] = marcar_desclassificado(out)
    return out


def tratar_nomes(caminho):
    print("Nome das corridas")
    df = pd.read_excel(caminho, sheet_name="Nome das corridas", dtype=object)
    df.columns = [re.sub(r"\s", "", str(c)) for c in df.columns]
    for c in df.columns:
        df[c] = df[c].map(lambda v: None if v is None or (isinstance(v, float) and math.isnan(v)) else v)
        df[c] = df[c].map(lambda v: limpar_espacos(v) if isinstance(v, str) else v)

    def data(v):
        if _na(v):
            return None
        if isinstance(v, (dt.datetime, pd.Timestamp)):
            return v.date()
        return dt.datetime.strptime(v, "%d/%m/%Y").date()

    def inteiro(v):
        if _na(v):
            return None
        return int(float(str(v).replace(",", ".")))

    out = pd.DataFrame({
        "id": df["ID"].map(inteiro).astype("Int64"),
        "corrida": df["Corrida"],
        "data": df["Data"].map(data),
        "cronometragem": df["Cronometragem"],
        "cidade": df["Cidade"].map(sem_acento),
        "empresa": df["Empresa"],
        "desclassificados": df["Desclassificados"].map(inteiro).astype("Int64"),
    })
    for c in [c for c in df.columns if c.lower().startswith("inscritos")]:
        out[c.lower().replace(".", "_")] = df[c].map(inteiro).astype("Int64")
    print(f"  {len(out)} linhas")
    return out


def validar_ids(chip, sport, nomes):
    erros = []
    rep = [int(i) for i in nomes["id"][nomes["id"].duplicated()].dropna().unique()]
    if rep:
        erros.append(f"IDs repetidos em Nome das corridas: {rep}")
    ids = set(nomes["id"].dropna())
    for nome, df in [("Chip Brasil", chip), ("Sport Timer", sport)]:
        faltam = sorted(int(i) for i in set(df["id_corrida"].dropna()) - ids)
        if faltam:
            erros.append(f"{nome}: id_corrida sem cadastro em Nome das corridas: {faltam}")
        sem_id = int(df["id_corrida"].isna().sum())
        if sem_id:
            erros.append(f"{nome}: {sem_id} linhas sem id_corrida")
    if erros:
        raise SystemExit("Problemas encontrados, nada foi carregado:\n  " + "\n  ".join(erros))


def salvar_excel(df, caminho, aba):
    try:
        _salvar_excel(df, caminho, aba)
    except PermissionError:
        raise SystemExit(f"Não consegui salvar {caminho}. Feche esse arquivo no Excel e rode de novo.")


def _salvar_excel(df, caminho, aba):
    df = df.copy()
    tempos = [c for c in df.columns if c.startswith("tempo") or c == "pace_medio"]
    for c in tempos:
        df[c] = df[c].map(lambda t: t.total_seconds() / 86400 if t is not None and not pd.isna(t) else None)
    with pd.ExcelWriter(caminho, engine="xlsxwriter",
                        date_format="dd/mm/yyyy", datetime_format="dd/mm/yyyy") as w:
        df.to_excel(w, sheet_name=aba, index=False)
        wb, ws = w.book, w.sheets[aba]
        f_tempo = wb.add_format({"num_format": "hh:mm:ss.000"})
        f_pace = wb.add_format({"num_format": "mm:ss"})
        f_data = wb.add_format({"num_format": "dd/mm/yyyy"})
        for i, c in enumerate(df.columns):
            if c.startswith("tempo"):
                ws.set_column(i, i, 14, f_tempo)
            elif c == "pace_medio":
                ws.set_column(i, i, 11, f_pace)
            elif c == "data":
                ws.set_column(i, i, 12, f_data)
        ws.freeze_panes(1, 0)
        ws.autofilter(0, 0, len(df), len(df.columns) - 1)
    print(f"  salvo {caminho}")


DDL = """
DROP TABLE IF EXISTS chip_brasil, sport_timer, nome_das_corridas CASCADE;

CREATE TABLE nome_das_corridas (
    id               integer PRIMARY KEY,
    corrida          text,
    data             date,
    cronometragem    text,
    cidade           text,
    empresa          text,
    desclassificados integer,
    {inscritos}
);

CREATE TABLE chip_brasil (
    pos            text,
    num            text,
    nome           text,
    equipe         text,
    sx             text,
    cat            text,
    tipo_cat       text,
    faixa_etaria   text,
    idade_min      integer,
    idade_max      integer,
    faixa_padrao   text,
    faixa_exata    boolean,
    pos_categoria  integer,
    categoria      text,
    tempo_oficial  interval,
    tempo_bruto    interval,
    pace_medio     interval,
    id_corrida     integer REFERENCES nome_das_corridas(id),
    distancia      numeric(5,2),
    caminhada      text,
    desclassificado text NOT NULL CHECK (desclassificado IN ('SIM', 'NÃO'))
);

CREATE TABLE sport_timer (
    pos            text,
    nome           text,
    sx             text,
    cidade         text,
    uf             char(2),
    num            text,
    tempo_oficial  interval,
    equipe         text,
    cat            text,
    tipo_cat       text,
    faixa_etaria   text,
    idade_min      integer,
    idade_max      integer,
    faixa_padrao   text,
    faixa_exata    boolean,
    categoria      text,
    id_corrida     integer REFERENCES nome_das_corridas(id),
    distancia      numeric(5,2),
    caminhada      text,
    desclassificado text NOT NULL CHECK (desclassificado IN ('SIM', 'NÃO'))
);

CREATE INDEX ON chip_brasil (id_corrida);
CREATE INDEX ON sport_timer (id_corrida);
"""


def carregar_postgres(url, chip, sport, nomes, esquema="public"):
    import psycopg
    from psycopg import sql

    inscritos = ",\n    ".join(f"{c} integer" for c in nomes.columns if c.startswith("inscritos"))
    ddl = DDL.format(inscritos=inscritos)

    def valor(v):
        if v is None or v is pd.NaT or (not isinstance(v, str) and pd.isna(v)):
            return None
        if isinstance(v, pd.Timedelta):
            return v.to_pytimedelta()
        if hasattr(v, "item"):
            return v.item()
        return v

    def linhas(df):
        for row in df.itertuples(index=False):
            yield tuple(valor(v) for v in row)

    with psycopg.connect(url) as con:
        with con.cursor() as cur:
            cur.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(esquema)))
            cur.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(esquema)))
            print(f"  esquema: {esquema}")
            cur.execute(ddl)
            for tabela, df in [("nome_das_corridas", nomes), ("chip_brasil", chip), ("sport_timer", sport)]:
                cols = ", ".join(df.columns)
                with cur.copy(f"COPY {tabela} ({cols}) FROM STDIN") as cp:
                    for r in linhas(df):
                        cp.write_row(r)
                print(f"  {tabela}: {len(df)} linhas carregadas")
        con.commit()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pasta", default=PASTA_CORRIDAS, help="pasta 'Corridas em GO'")
    ap.add_argument("--pg", default=PG_URL, help="postgresql://usuario:senha@host:5432/banco")
    ap.add_argument("--esquema", default=ESQUEMA)
    ap.add_argument("--sem-banco", action="store_true", help="não carrega no Postgres")
    ap.add_argument("--sem-excel", action="store_true", help="não salva as planilhas tratadas")
    a = ap.parse_args()

    chip = tratar_chip(arquivos_xlsx(os.path.join(a.pasta, PASTA_CHIP)))
    sport = tratar_sport(arquivos_xlsx(os.path.join(a.pasta, PASTA_SPORT)))
    nomes = tratar_nomes(achar_nome_das_corridas(a.pasta))

    print("Equipes")
    cidades = cidades_conhecidas(sport, nomes)
    mapa = carregar_padronizacao(a.pasta)
    for df in (chip, sport):
        df["equipe"] = df["equipe"].map(lambda v: padronizar_equipe(v, cidades, mapa))
    print(f"  {pd.concat([chip['equipe'], sport['equipe']]).str.split(' / ').explode().nunique()} equipes diferentes")

    validar_ids(chip, sport, nomes)

    if SALVAR_EXCEL and not a.sem_excel:
        saida = os.path.join(a.pasta, "Tratadas")
        os.makedirs(saida, exist_ok=True)
        salvar_excel(chip, os.path.join(saida, "Chip_Brasil_tratada.xlsx"), "Chip Brasil")
        salvar_excel(sport, os.path.join(saida, "Sport_Timer_tratada.xlsx"), "Sport Timer")
        salvar_excel(nomes, os.path.join(saida, "Nome_das_corridas_tratada.xlsx"), "Nome das corridas")
    if a.pg and not a.sem_banco and "usuario:senha@" in a.pg:
        raise SystemExit("Falta a conexão com o banco: crie o arquivo conexao.txt na pasta "
                         f"{a.pasta} com uma linha, por exemplo:\n"
                         "  postgresql://postgres:SUA_SENHA@localhost:5432/SEU_BANCO"
                         + ("\n(as planilhas tratadas já foram salvas em Tratadas)"
                            if SALVAR_EXCEL and not a.sem_excel else ""))
    if a.pg and not a.sem_banco:
        print("PostgreSQL")
        carregar_postgres(a.pg, chip, sport, nomes, a.esquema)


if __name__ == "__main__":
    main()
