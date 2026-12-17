# 🏃 Corridas de Rua em Goiás — Análise de Dados 2025

Feito por **Alexandre Matos** · [LinkedIn](https://www.linkedin.com/in/alexandrermatos-)

Este projeto reúne, organiza e padroniza os **resultados oficiais das corridas de rua de Goiás em 2025**, publicados por duas empresas de cronometragem: **Chip Brasil** e **Sport Timer**.

Os resultados estavam espalhados em sites, PDFs e arquivos de formatos diferentes, cada corrida com o seu jeito de escrever nomes, equipes, categorias e tempos. O objetivo foi transformar tudo isso numa **base única, limpa e consultável**, pronta para análise, tanto em planilhas quanto num banco de dados PostgreSQL.

> **Em números (2025):** 182 corridas cadastradas · cerca de 112 mil resultados (74.723 da Chip Brasil e 37.314 da Sport Timer) · mais de 3.600 grafias diferentes de equipes padronizadas em cerca de 1.000 equipes.


<p align="center">
  <img src="imagens/Geral%20das%20corridas.png" alt="Corridas de rua em Goiás em 2025, em números" width="560">
</p>
---

## 📌 Sumário

- [De onde vêm os dados](#-de-onde-vêm-os-dados)
- [Visão geral do processo](#-visão-geral-do-processo)
- [Etapa 1: Coleta](#etapa-1-coleta)
- [Etapa 2: Conversão de PDFs e arquivos da cronometragem](#etapa-2-conversão-de-pdfs-e-arquivos-da-cronometragem)
- [Etapa 3: Padronização das equipes](#etapa-3-padronização-das-equipes)
- [Etapa 4: Tratamento e carga (`Git - tratar corridas.py`)](#etapa-4-tratamento-e-carga-git---tratar-corridaspy)
- [Regras de tratamento](#-regras-de-tratamento)
- [Modelo do banco de dados](#-modelo-do-banco-de-dados)
- [Como os dados ficaram](#-como-os-dados-ficaram)
- [Análises](#-análises)
- [Tecnologias](#-tecnologias)
- [Próximos passos](#-próximos-passos)

---

## 📥 De onde vêm os dados

| Fonte | Formato em que os resultados chegam |
|---|---|
| **Chip Brasil** | Tabelas no site (copiadas para o Excel). A partir de 2026, também os arquivos de resultado do sistema de cronometragem (Wiclax, `.clax` / XML) |
| **Sport Timer** | Tabelas no site e PDFs de resultado, em dois layouts diferentes (antigo e novo) |
| **Nome das corridas.xlsx** | Cadastro feito por mim: uma linha por corrida, com Id, nome, data, cidade, organizadora e cronometragem |

Todos os resultados são **públicos**, divulgados pelas próprias cronometradoras.

---

## 🔄 Visão geral do processo

```mermaid
flowchart LR
    A[Sites das<br>cronometradoras] -->|copiar e colar| C[Planilhas por ano<br>uma aba por corrida]
    B1[PDFs<br>Sport Timer] -->|converter_sporttimer.py| C
    B2[Arquivos .clax<br>Chip Brasil · a partir de 2026] -->|converter_chipbrasil.py| C
    C --> E[Git_ gerar padronização equipes.py]
    E --> F[Equipes - padronizacao.xlsx<br>revisada à mão]
    C --> G[Git - tratar corridas.py]
    F --> G
    N[Nome das corridas.xlsx] --> G
    G --> H[(PostgreSQL<br>schema corridas)]
    G --> I[Planilhas tratadas<br>.xlsx de backup]
```

---

## Etapa 1: Coleta

O começo foi manual: para cada corrida, **copiei os resultados do site da cronometradora e colei numa planilha do Excel**, uma **aba por corrida**, com o **Id da corrida** no nome da aba. Em 2025, todos os resultados da Chip Brasil foram coletados assim. Esse Id liga cada resultado ao cadastro em `Nome das corridas.xlsx`.

Os arquivos ficam separados por empresa e por ano, por exemplo `Chip Brasil/Chip_Brasil_2025.xlsx` e `Sport Timer/Sport_Timer_2025.xlsx`. Para incluir um ano novo, basta colocar o arquivo novo na pasta: o tratamento lê todos.

---

## Etapa 2: Conversão de PDFs e arquivos da cronometragem

Algumas corridas não tinham tabela para copiar: só PDF ou o arquivo bruto da cronometragem. Para não digitar nada à mão, criei dois conversores que geram as mesmas colunas das planilhas coladas.

**`converter_sporttimer.py` (PDF → Excel)**
- Reconhece os **dois layouts de PDF** da Sport Timer.
- No layout antigo, nome e cidade vêm colados na mesma coluna. O script usa a **posição horizontal de cada palavra na página** (a coordenada do cabeçalho "Cidade") para separar um do outro.
- No layout novo, calcula a colocação dentro da categoria.

**`converter_chipbrasil.py` (Wiclax `.clax` / XML → Excel)**, *usado a partir de 2026*
- Pensado para substituir o copiar e colar dos resultados da Chip Brasil.
- Lê o XML do sistema de cronometragem: inscritos, resultados (tempo líquido, tempo bruto, pace), percursos e distâncias.
- Calcula a **colocação geral** (por tempo líquido, dentro de cada percurso) e a **colocação na categoria**.
- Atletas no percurso *DESCLASSIFICADO* recebem posição 0 e distância 0.
- **Não copia dados pessoais** que vêm no arquivo (CPF, e-mail, telefone).

---

## Etapa 3: Padronização das equipes

O campo "equipe" é digitado pelo próprio atleta na inscrição, e isso gera muita variação:

| Como o atleta escreveu | Como fica |
|---|---|
| `Cytyrunners`, `Cyti Runners`, `Citty Runners`, `CITY RUNNERS` | City Runners |
| `@city runners`, `/City Runners` | City Runners |
| `City Runners/My Coach` | City Runners / My Coach (conta para as duas) |
| `Não`, `Sem equipe`, `-`, `N/A`, `Nenhuma` | Sem Equipe |

O script **`Git_ gerar padronização equipes.py`** lê todas as equipes e monta a planilha **`Equipes - padronizacao.xlsx`**, agrupando as variações parecidas:
- remove acentos, símbolos no começo (`@ # - * ?`) e espaços extras;
- compara os nomes por **similaridade de texto** (biblioteca `rapidfuzz`) e por uma **chave fonética** que entende erros comuns de digitação (y/i, letras dobradas, *runners/runes/runers*);
- sugere um **"Nome certo"** para cada grupo e marca com **"conferir"** os casos duvidosos.

A planilha é **revisada à mão** (só a coluna "Nome certo"). Ao rodar de novo, o script mantém tudo o que foi corrigido, inclui as equipes novas marcadas como **NOVA** e guarda um **backup** da versão anterior.

> ~3.600 grafias diferentes → ~1.000 equipes.

---

## Etapa 4: Tratamento e carga (`Git - tratar corridas.py`)

É o coração do projeto. Em uma execução, o script:

1. Lê **todas as planilhas** das pastas `Chip Brasil` e `Sport Timer` (todas as abas, todos os anos) e o `Nome das corridas.xlsx`.
2. Aplica as **regras de tratamento** abaixo: nomes, tempos, pace, categorias, faixas etárias, equipes e desclassificados.
3. **Valida** os Ids: todo resultado precisa ter uma corrida cadastrada.
4. Salva as **planilhas tratadas** em `Tratadas/`, como backup e para quem prefere Excel.
5. **Cria as tabelas e carrega tudo no PostgreSQL** (schema `corridas`), usando `COPY` para ser rápido.

A senha do banco fica num arquivo separado (`conexao.txt`), fora do código e fora do repositório.

---

## 🧹 Regras de tratamento

**Nomes e textos**
- Atletas com **Iniciais Maiúsculas** e partículas em minúsculo: *Maria **da** Silva **dos** Santos* (de, da, das, do, dos, di, e).
- Sem acentos e sem espaços duplicados, para que *"José"* e *"Jose"* sejam a mesma pessoa.
- Cidade e UF separadas em colunas próprias.

**Tempos e pace**
- Tempos convertidos para o tipo **intervalo** (`hh:mm:ss`), para dar para somar, comparar e calcular médias.
- Pace em **min/km**. Quando a corrida informa **velocidade (km/h)**, ela é convertida para pace.
- Quando o pace não vem, é calculado: **tempo ÷ distância**.
- Valores que o Excel tinha transformado em número por engano são descartados, não corrigidos "no chute".

**Categorias e faixas etárias**

Cada corrida tem as suas categorias (*F 35a39*, *M 25-29*, *60+*, *Até 19*...). Para comparar corridas diferentes, todo resultado é colocado numa **faixa padrão**:

**Até 17 · 18-29 · 30-39 · 40-49 · 50-59 · 60-69 · 70+**

- A idade é lida do nome da categoria (*35a39*, *35-39*, *35/39*, *60+*, *60 ou mais*, *até 19*...).
- Faixa fechada: vale a **idade do meio** (25 a 34 → 29,5 → **30-39**).
- Faixa aberta: vale a idade de início (*60+* → **60-69**) ou a final (*até 19* → **18-29**).
- Cada resultado é marcado como **exato** (a categoria cabe inteira na faixa padrão) ou **aproximado**.
- O sexo vem da coluna de sexo; se estiver vazia, é tirado da categoria.
- Categorias sem idade (Geral, Top 5, PCD, Caminhada) ficam fora das análises por faixa.

**Desclassificados**
- Nova coluna **`desclassificado`** (`SIM` / `NÃO`): posição geral 0 **e** distância vazia ou 0.
- Resultados com posição 0 mas com tempo e distância (ex.: caminhadas sem classificação) **não** são desclassificados.

**Qualidade dos dados**
- Resultados com **pace impossível** ou com **distância diferente da escrita na categoria** (ex.: categoria "3K" com distância 6) são sinalizados para conferência, e não apagados.

---

## 🗄️ Modelo do banco de dados

Schema **`corridas`**, com três tabelas:

```
nome_das_corridas (1) ──< (N) chip_brasil
                  (1) ──< (N) sport_timer
```

| Tabela | Conteúdo | Principais colunas |
|---|---|---|
| `nome_das_corridas` | Uma linha por corrida | `id`, `corrida`, `data`, `cidade`, `empresa` (organizadora), `cronometragem` |
| `chip_brasil` | Um resultado por linha | `id_corrida`, `pos`, `nome`, `equipe`, `sx`, `cat`, `faixa_padrao`, `faixa_exata`, `tempo_oficial`, `tempo_bruto`, `pace_medio`, `distancia`, `desclassificado` |
| `sport_timer` | Um resultado por linha | `id_corrida`, `pos`, `nome`, `equipe`, `sx`, `cidade`, `uf`, `cat`, `faixa_padrao`, `tempo_oficial`, `distancia`, `desclassificado` |

Tipos usados: `interval` para tempos e pace, `numeric` para distância, `boolean` para `faixa_exata` e `text` com `CHECK ('SIM','NÃO')` para `desclassificado`, além de chave estrangeira para a corrida.

Exemplo de consulta: **pace médio por faixa etária e sexo nos 5 km**

```sql
select faixa_padrao, sx,
       justify_interval(avg(pace_medio)) as pace_medio,
       count(*) as atletas
from corridas.chip_brasil
where distancia = 5
  and desclassificado = 'NÃO'
  and faixa_padrao is not null
group by faixa_padrao, sx
order by faixa_padrao, sx;
```

---

## 🧾 Como os dados ficaram

Depois do tratamento, cada resultado vira uma linha padronizada no PostgreSQL, com o mesmo formato para as duas cronometradoras: nomes em Iniciais Maiúsculas, tempos como intervalo, pace em min/km, faixa etária padrão, equipe padronizada e a marcação de desclassificado.

**Tabela nome_das_corridas: uma linha por corrida**

<img src="imagens/Banco%20de%20dados%20-%20Nome%20das%20corridas.png" alt="Tabela nome_das_corridas: uma linha por corrida" width="100%">

**Tabela chip_brasil: um resultado por linha**

<img src="imagens/Banco%20de%20dados%20-%20Chip%20Brasil.png" alt="Tabela chip_brasil: um resultado por linha" width="100%">

**Tabela sport_timer: um resultado por linha**

<img src="imagens/Banco%20de%20dados%20-%20Sport%20Timer.png" alt="Tabela sport_timer: um resultado por linha" width="100%">

---

## 📊 Análises

Com a base pronta, as perguntas viram consultas. Alguns dos resultados de 2025:

### Panorama

<table>
  <tr><td width="50%" align="center"><img src="imagens/Maiores%20corridas.png" alt="As maiores corridas de Goiás"><br><sub>As maiores corridas de Goiás</sub></td><td width="50%" align="center"><img src="imagens/Ficha%20da%20maior%20corrida.png" alt="Ficha técnica da maior corrida do ano"><br><sub>Ficha técnica da maior corrida do ano</sub></td></tr>
  <tr><td width="50%" align="center"><img src="imagens/Corridas%20por%20mes.png" alt="Em qual mês os corredores mais participam"><br><sub>Em qual mês os corredores mais participam</sub></td><td width="50%" align="center"><img src="imagens/Participacao%20por%20distancia.png" alt="Distâncias preferidas dos corredores"><br><sub>Distâncias preferidas dos corredores</sub></td></tr>
</table>

### Corredores

<table>
  <tr><td width="50%" align="center"><img src="imagens/Piramide%20et%C3%A1ria.png" alt="Pirâmide etária dos corredores"><br><sub>Pirâmide etária dos corredores</sub></td><td width="50%" align="center"><img src="imagens/Pace%20m%C3%A9dio%20por%20faixa%20et%C3%A1ria.png" alt="Pace médio por faixa etária e sexo"><br><sub>Pace médio por faixa etária e sexo</sub></td></tr>
  <tr><td width="50%" align="center"><img src="imagens/Recorde%20de%20cada%20distancia.png" alt="Recorde de cada distância"><br><sub>Recorde de cada distância</sub></td><td width="50%" align="center"><img src="imagens/Equipes%20mais%20frequentes.png" alt="Equipes mais frequentes"><br><sub>Equipes mais frequentes</sub></td></tr>
</table>

### Onde e com quem

<table>
  <tr><td width="50%" align="center"><img src="imagens/Corrida%20por%20cidades.png" alt="Onde tem corrida de rua em Goiás"><br><sub>Onde tem corrida de rua em Goiás</sub></td><td width="50%" align="center"><img src="imagens/Corridas%20por%20cronometragem.png" alt="Corridas por cronometragem"><br><sub>Corridas por cronometragem</sub></td></tr>
</table>

---


## 🛠️ Tecnologias

- **Python**: pandas, openpyxl, xlsxwriter, rapidfuzz (similaridade de texto), pdfplumber (leitura de PDF), psycopg 3
- **PostgreSQL**: tipos `interval` e `numeric`, chaves estrangeiras, carga com `COPY`
- **Excel**: coleta inicial e planilhas de saída

---

## 🚀 Próximos passos

- Um **painel interativo** com as análises: pace por faixa etária, recordes, equipes, cidades, distribuição dos tempos, etc. *(em breve)*
- Incluir os dados de **2026** e comparar a evolução ano a ano.

---

*Dados: resultados oficiais publicados por Chip Brasil e Sport Timer.*
