import argparse
import os
import re
from collections import Counter, defaultdict

import pandas as pd
from rapidfuzz import fuzz
from rapidfuzz.distance import Levenshtein

import importlib.util

_spec = importlib.util.spec_from_file_location(
    "tratar_corridas", os.path.join(os.path.dirname(os.path.abspath(__file__)), "Git - tratar corridas.py"))
t = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(t)

RUNNER = re.compile(r"^r(u|uu|a|o|i)n+(er|ers|es|eers|ner|ners|nes|ing|ig|ning|nig|ninng|nys|ns|rs|eres|era|ere|"
                    r"erss|nes|ns|y|s|e|n|g|ig|eer|eeres)?$|^rum+$|^run+s?$")
GENERICAS = {"equipe", "eqp", "team", "tean", "teen", "time", "grupo", "assessoria", "acessoria", "assesoria",
             "asessoria", "assessora", "assessori", "acessória", "esportiva", "esportivo", "esportes", "esporte",
             "ae", "club", "clube", "de", "da", "do", "dos", "das", "e", "the", "os", "as", "o", "a",
             "corrida", "corridas"}
SUFIXOS = re.compile(r"(r(u|uu|a|o)n+(ers?|es|ing|ig|ning|nig|s|y|eres|eers|n|nrs|rs)?|rum|team|tean|teen|time|club|clube|"
                     r"assessoria|acessoria)$")

VAZIO_INICIO = ("nao ", "nenh", "nem uma", "ninguem", "sem equip", "sem grupo", "sem time", "sem assess",
                "sem acess", "sem patr", "sem prat", "sem nome", "semequipe", "sem esquipe", "sem caract",
                "sem carater", "nao participo", "nao faco", "nao possui", "nao tenho", "nao tem")
VAZIO_IGUAL = {"nao", "n", "na", "n a", "nt", "n t", "n tem", "no", "none", "nada", "nulo", "s n", "s e", "teste",
               "independente", "indiv", "indv", "ind", "particular", "inscrito", "confirmado", "participante",
               "outra", "isento", "nenhum", "nehuma", "nenhuma", "sem", "x", "xx", "xxx", "geral", "nome equipe",
               "patrocinador", "patrocinadores", "patrocinadora", "aviso", "possuo", "mudar a categoria", "nap",
               "naon", "naoy", "ok", "sim", "corredor", "corrida", "atleta", "atletas", "equipe", "individual"}


def eh_vazio(k, cidades):
    sem_esp = k.replace(" ", "")
    if k in VAZIO_IGUAL or k.startswith(VAZIO_INICIO):
        return "não tem equipe"
    if re.fullmatch(r"x+", sem_esp) or len(re.sub(r"[^a-z]", "", k)) < 2:
        return "sem letras"
    if (("avuls" in sem_esp or "volso" in sem_esp or "vulso" in sem_esp) and len(sem_esp) <= 14) or \
            (sem_esp[:1] == "a" and 4 <= len(sem_esp) <= 9 and fuzz.ratio(sem_esp, "avulso") >= 72):
        return "avulso"
    if re.search(r"(gmail|hotmail|yahoo|outlook|msn|www)\b|gmail|\bcom br$", k):
        return "e-mail"
    if len(re.sub(r"\D", "", k)) >= 8:
        return "telefone/documento"
    cidade = re.sub(r"\s(go|g|mg|df|mt|ms|to|sp)$", "", k)
    if cidade in cidades:
        return "nome de cidade"
    return ""


def nucleo(nome):
    k = t.chave_equipe(nome)
    toks = [x for x in k.split() if not RUNNER.match(x) and x not in GENERICAS]
    j = "".join(toks)
    anterior = None
    while j != anterior and len(j) > 4:
        anterior = j
        j = SUFIXOS.sub("", j)
    j = re.sub(r"^(equipe|team|time|grupo)", "", j)
    return j or k.replace(" ", "")


class Uniao:
    def __init__(self):
        self.pai = {}

    def achar(self, x):
        self.pai.setdefault(x, x)
        while self.pai[x] != x:
            self.pai[x] = self.pai[self.pai[x]]
            x = self.pai[x]
        return x

    def unir(self, a, b):
        ra, rb = self.achar(a), self.achar(b)
        if ra != rb:
            self.pai[rb] = ra


def agrupar(variantes):
    nuc = {v: nucleo(v) for v in variantes}
    u = Uniao()
    por_nuc = defaultdict(list)
    for v, n in nuc.items():
        por_nuc[n].append(v)
        u.achar(n)
    nucs = sorted(por_nuc)
    blocos = defaultdict(list)
    for n in nucs:
        blocos[n[:2]].append(n)
    for bloco in blocos.values():
        for i, a in enumerate(bloco):
            for b in bloco[i + 1:]:
                menor = min(len(a), len(b))
                if menor < 5:
                    continue
                lim = 90 if menor >= 8 else 92
                if fuzz.ratio(a, b) >= lim or (menor >= 10 and (a.startswith(b) or b.startswith(a))):
                    u.unir(a, b)
    return {v: u.achar(n) for v, n in nuc.items()}


def fonetica(nome):
    k = re.sub(r"[^a-z0-9]", "", t.chave_equipe(nome))
    k = k.replace("y", "i").replace("ph", "f").replace("w", "u").replace("k", "c")
    k = re.sub(r"(?<=[a-z])\d+$", "", k)
    k = re.sub(r"(.)\1+", r"\1", k)
    k = re.sub(r"(?<!t)r[uaoie]{1,2}[nm]{1,2}(ers|er|es|e|s|ing|ig|is|i|ners|ner|nes|rs|ns|us)?$", "run", k)
    return k


def juntar_parecidos(grupos, variantes):
    total = Counter()
    for v, g in grupos.items():
        total[g] += variantes[v]
    principal = {}
    for v, g in sorted(grupos.items(), key=lambda x: -variantes[x[0]]):
        principal.setdefault(g, v)
    fon = {g: fonetica(v) for g, v in principal.items()}
    ordem = sorted(total, key=lambda g: -total[g])
    destino, juntados = {}, {}
    por_fon = {}
    for g in ordem:
        f = fon[g]
        if len(f) >= 6 and f in por_fon:
            destino[g] = por_fon[f]
        else:
            por_fon.setdefault(f, g)
    grandes = [g for g in ordem if g not in destino and total[g] >= 10]
    for g in ordem:
        if g in destino or total[g] > 30:
            continue
        f = fon[g]
        if len(f) < 6:
            continue
        for G in grandes:
            if G == g or total[G] < 5 * total[g]:
                continue
            F = fon[G]
            if abs(len(F) - len(f)) <= 1 and F[:2] == f[:2] and fuzz.ratio(f, F) >= 85 and \
                    Levenshtein.distance(f, F) <= (1 if len(f) < 10 else 2):
                destino[g] = G
                break
    def final(g):
        vistos = 0
        while g in destino and vistos < 10:
            g, vistos = destino[g], vistos + 1
        return g
    novos = {}
    for v, g in grupos.items():
        G = final(g)
        novos[v] = G
        if G != g:
            juntados[v] = principal[G]
    return novos, juntados


def contar_equipes(pasta):
    chip = t.tratar_chip(t.arquivos_xlsx(os.path.join(pasta, t.PASTA_CHIP)))
    sport = t.tratar_sport(t.arquivos_xlsx(os.path.join(pasta, t.PASTA_SPORT)))
    nomes = t.tratar_nomes(t.achar_nome_das_corridas(pasta))
    cidades = t.cidades_conhecidas(sport, nomes)
    cont = Counter()
    for v in pd.concat([chip["equipe"], sport["equipe"]]):
        for p in t.partes_equipe(v, cidades):
            if not t.equipe_vazia(p):
                cont[p] += 1
    return cont, cidades


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pasta", default=t.PASTA_CORRIDAS)
    a = ap.parse_args()
    caminho = os.path.join(a.pasta, t.ARQUIVO_EQUIPES)

    print("Lendo as planilhas…")
    cont, cidades = contar_equipes(a.pasta)

    existentes, grupo_antigo = {}, {}
    extras, linhas_antigas, colunas_extras = {}, {}, [ANOTACOES]
    if os.path.exists(caminho):
        fazer_backup(caminho)
        ant = pd.read_excel(caminho, sheet_name=0, dtype=str, keep_default_na=False, na_values=[""])
        colunas_extras += [c for c in ant.columns
                           if t.chave_equipe(c) not in PADRAO and c not in colunas_extras and
                           not str(c).startswith("Unnamed")]
        for _, r in ant.iterrows():
            var = r.get("Variante")
            if isinstance(var, str) and var.strip():
                k = t.chave_equipe(var)
                extras[k] = {c: ("" if pd.isna(r.get(c)) else r.get(c)) for c in colunas_extras if c in ant.columns}
                linhas_antigas[k] = r
        ant.columns = [t.chave_equipe(c) for c in ant.columns]
        for var, gr in zip(ant["variante"], ant.get("grupo", pd.Series([""] * len(ant)))):
            if isinstance(var, str):
                grupo_antigo[t.chave_equipe(var)] = gr
        for var, certo in zip(ant["variante"], ant["nome certo"]):
            if isinstance(var, str):
                if isinstance(certo, str) and t.chave_equipe(certo) == "vazio":
                    certo = t.SEM_EQUIPE
                existentes[t.chave_equipe(var)] = certo if isinstance(certo, str) else ""
        print(f"Planilha anterior: {len(existentes)} variantes revisadas mantidas")

    por_chave = defaultdict(Counter)
    for nome, n in cont.items():
        por_chave[t.chave_equipe(nome)][nome] += n
    variantes = {}
    for k, c in por_chave.items():
        variantes[c.most_common(1)[0][0]] = sum(c.values())

    vazios = {v: eh_vazio(t.chave_equipe(v), cidades) for v in variantes}
    nucleos_equipes = Counter(nucleo(v) for v in variantes if not vazios[v])
    aviso_cidade = set()
    for v, motivo in vazios.items():
        if motivo in ("nome de cidade", "sem letras", "avulso") and nucleos_equipes[nucleo(v)] > 0:
            vazios[v] = ""
            if motivo == "nome de cidade":
                aviso_cidade.add(v)
    normais = [v for v in variantes if not vazios[v]]
    grupos = agrupar(normais)
    grupos, juntados = juntar_parecidos(grupos, {v: variantes[v] for v in normais})

    linhas = []
    membros = defaultdict(list)
    for v in normais:
        membros[grupos[v]].append(v)
    for g, vs in membros.items():
        vs.sort(key=lambda v: -variantes[v])
        ja = [existentes[t.chave_equipe(v)] for v in vs if t.chave_equipe(v) in existentes]
        if len(vs) < 2 and not ja:
            continue
        boas = [v for v in vs if v not in aviso_cidade and len(re.sub(r"[^A-Za-z]", "", v)) >= 3] or vs
        sugestao = Counter(x for x in ja if x).most_common(1)[0][0] if any(ja) else boas[0]
        total = sum(variantes[v] for v in vs)
        chaves_grupo = {t.chave_equipe(x) for x in vs}
        g_ant_principal = grupo_antigo.get(t.chave_equipe(vs[0]))
        for v in vs:
            k = t.chave_equipe(v)
            certo, obs_junta = existentes.get(k) or sugestao, ""
            if v in juntados:
                obs_junta = f"juntado com {juntados[v]} (nome parecido): conferir"
                if k in existentes and grupo_antigo.get(k) != g_ant_principal and \
                        t.chave_equipe(existentes[k]) in chaves_grupo and \
                        t.chave_equipe(existentes[k]) != t.chave_equipe(sugestao):
                    obs_junta = f"trocado de '{existentes[k]}' para '{sugestao}' (nome parecido): conferir"
                    certo = sugestao
            linhas.append(dict(total=total, grupo_ref=g, Variante=v, Participações=variantes[v],
                               **{"Nome certo": certo},
                               Observação="; ".join(x for x in [
                                   "conferir: pode ser só o nome da cidade" if v in aviso_cidade else "",
                                   obs_junta,
                                   "" if k in existentes or not existentes else "NOVA"] if x)))
    for v, motivo in vazios.items():
        if not motivo:
            continue
        k = t.chave_equipe(v)
        linhas.append(dict(total=-1, grupo_ref="~vazio", Variante=v, Participações=variantes[v],
                           **{"Nome certo": existentes.get(k) or t.SEM_EQUIPE},
                           Observação=(f"sugestão Sem Equipe: {motivo}" + ("" if k in existentes or not existentes
                                                                       else " · NOVA"))))

    ja_listadas = {t.chave_equipe(l["Variante"]) for l in linhas}
    grupo_do_nome = {}
    for l in linhas:
        grupo_do_nome.setdefault(t.chave_equipe(l["Nome certo"]), (l["total"], l["grupo_ref"]))
    mantidas = 0
    for k, r in linhas_antigas.items():
        if k in ja_listadas:
            continue
        certo = existentes.get(k, "")
        total, g = grupo_do_nome.get(t.chave_equipe(certo), (0, f"~mantida {t.chave_equipe(certo)}"))
        linhas.append(dict(total=total, grupo_ref=g, Variante=r["Variante"], Participações=0,
                           **{"Nome certo": certo}, Observação="mantida: não aparece nos dados atuais"))
        ja_listadas.add(k)
        mantidas += 1
    if mantidas:
        print(f"  {mantidas} linhas da planilha anterior mantidas (não aparecem nos dados atuais)")

    df = pd.DataFrame(linhas).sort_values(["total", "grupo_ref", "Participações"], ascending=[False, True, False])
    ordem = {g: i + 1 for i, g in enumerate(df["grupo_ref"].drop_duplicates())}
    df.insert(0, "Grupo", df["grupo_ref"].map(ordem))
    for c in colunas_extras:
        df[c] = [extras.get(t.chave_equipe(v), {}).get(c, "") for v in df["Variante"]]
    df = df[["Grupo", "Variante", "Participações", "Nome certo", "Observação"] + colunas_extras]
    salvar(df, caminho)
    sem = df["Nome certo"].map(t.chave_equipe).isin(["vazio", t.chave_equipe(t.SEM_EQUIPE)])
    n_grupos = df[~sem]["Grupo"].nunique()
    print(f"\nSalvo: {caminho}")
    print(f"  {n_grupos} grupos de equipes parecidas · {len(df)} variantes no total")
    print(f"  {int(sem.sum())} como Sem Equipe")


PADRAO = {"grupo", "variante", "participacoes", "nome certo", "observacao"}
ANOTACOES = "Minhas anotações"


def fazer_backup(caminho):
    import shutil
    from datetime import datetime
    pasta = os.path.join(os.path.dirname(caminho), "Backups padronizacao")
    os.makedirs(pasta, exist_ok=True)
    nome = os.path.splitext(os.path.basename(caminho))[0]
    destino = os.path.join(pasta, f"{nome} {datetime.now():%Y-%m-%d %H%M%S}.xlsx")
    shutil.copy2(caminho, destino)
    print(f"Backup da planilha anterior: {destino}")


def salvar(df, caminho):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    try:
        with pd.ExcelWriter(caminho, engine="openpyxl") as w:
            df.to_excel(w, sheet_name="Padronização", index=False)
            ws = w.sheets["Padronização"]
            from openpyxl.utils import get_column_letter
            for i in range(1, df.shape[1] + 1):
                ws.column_dimensions[get_column_letter(i)].width = ([8, 46, 14, 40, 44] + [40] * 50)[i - 1]
            cab = PatternFill("solid", fgColor="1F4E78")
            for c in ws[1]:
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = cab
            cinza = PatternFill("solid", fgColor="EEF2F7")
            amarelo = PatternFill("solid", fgColor="FFF4CC")
            anterior, faixa = None, False
            for r in range(2, ws.max_row + 1):
                g = ws.cell(r, 1).value
                if g != anterior:
                    faixa, anterior = not faixa, g
                for c in range(1, df.shape[1] + 1):
                    if faixa:
                        ws.cell(r, c).fill = cinza
                ws.cell(r, 4).fill = amarelo
                ws.cell(r, 4).font = Font(bold=True)
            ws.freeze_panes = "B2"
            ws.auto_filter.ref = ws.dimensions

            como = pd.DataFrame({"Como usar": [
                "1. Cada GRUPO junta nomes de equipe parecidos. A coluna amarela 'Nome certo' já vem com uma sugestão.",
                "2. Corrija o 'Nome certo' quando a sugestão estiver errada. Pode mudar só uma linha, se uma "
                "variante caiu no grupo errado.",
                "3. Escreva Sem Equipe quando não for uma equipe de verdade (ex.: 'Avulsso', 'Não Tenho', e-mails, "
                "telefones). Quem deixou a equipe em branco também fica como Sem Equipe.",
                "4. Equipes que não aparecem aqui não têm variações e ficam como estão. Para renomear uma delas, "
                "acrescente uma linha com a Variante e o Nome certo.",
                "5. Salve e rode o tratar_corridas.py. Rodar o gerar_padronizacao_equipes.py de novo "
                "(ex.: com corridas de 2026) mantém o que você já escreveu e marca as variantes NOVAS.",
                "6. A coluna Observação é refeita a cada vez (NOVA, conferir, juntado...). Para anotar algo seu, "
                "use a coluna 'Minhas anotações' (ou crie outras colunas): elas são mantidas linha por linha.",
                "7. Linhas que você acrescentou e que não aparecem nos dados atuais são mantidas, com a "
                "observação 'mantida'.",
                "8. Antes de regravar, o script guarda uma cópia da planilha anterior na pasta "
                "'Backups padronizacao', com data e hora no nome.",
                "Os nomes ficam sem acento e com Iniciais Maiúsculas, igual ao resto do banco.",
            ]})
            como.to_excel(w, sheet_name="Como usar", index=False)
            w.sheets["Como usar"].column_dimensions["A"].width = 120
            for c in w.sheets["Como usar"]["A"]:
                c.alignment = Alignment(wrap_text=True)
    except PermissionError:
        raise SystemExit(f"Feche {caminho} no Excel e rode de novo.")


if __name__ == "__main__":
    main()
