# MacaubaSAF-Opt

Ferramenta aberta em Python para otimizar, com dois objetivos (**maximizar o VPL** e **minimizar as emissões de CO₂e da cadeia**), a produção de SAF pela rota HEFA a partir de óleo de polpa de macaúba cultivada em pastagens degradadas no Brasil.

Acompanha o artigo: Ribeiro TM, Ensinas AV. *From degraded pasture to jet fuel: a profit–climate design of Brazil's macaúba SAF supply chain.* Submetido à Biofuels, Bioproducts and Biorefining (2026). Versão arquivada: https://doi.org/10.5281/zenodo.25070876.

Modelo MILP em **Pyomo**, resolvido com **HiGHS** (solver aberto). A fronteira de Pareto é gerada pelo **ε-restrito aumentado (AUGMECON)**.

## Instalação

```bash
pip install -r requirements.txt
```

## Uso rápido

```bash
# caso demonstrativo (resolução UF), 11 pontos da fronteira de Pareto
PYTHONPATH=src python -m macauba_saf.run --points 11 --out results/base

# mudar parâmetros sem editar o YAML (caminho=valor)
PYTHONPATH=src python -m macauba_saf.run --set prices.saf_usd_t=2600 \
    --set hydrogen.green_electrolysis.cost_usd_kg=3.0 --out results/h2_3usd

# usar a base por microrregião (ver abaixo)
PYTHONPATH=src python -m macauba_saf.run --regions data/regions_microrregiao.csv --out results/micro

# testes
PYTHONPATH=src python -m pytest -q tests
```

Saídas em `--out`:
- `pareto_summary.csv`: para cada solução (máx VPL, mín GHG e pontos da fronteira): VPL, TIR, payback simples e descontado, preço mínimo de venda do SAF, emissões da cadeia, intensidade de carbono do SAF (com e sem estoque de carbono), área convertida, rotas de H₂ e de calor, e módulos HEFA instalados.
- `solutions.json`: detalhes de cada solução, incluindo área por região e classe de degradação, fluxos de óleo e SAF, emissões por etapa e fluxo de caixa anual.
- `pareto_front.png`: fronteira VPL × emissões.

## Estrutura

```
config/parameters.yaml        parâmetros com unidade, fonte e status (fonte | derivado | premissa)
data/build_demo_data.py       gera os CSVs do caso demonstrativo a partir de fontes reais
data/regions_uf_bolfe2024.csv regiões candidatas (área degradada por classe, coordenadas)
data/hefa_sites.csv           refinarias existentes e sítios greenfield candidatos
data/airports_demand.csv      aeroportos e participação na demanda nacional de QAV
tools/prepare_regions_microrregiao.py  monta a base por microrregião (LAPIG + DTB/IBGE)
src/macauba_saf/
  params.py     leitura de parâmetros e dados
  geo.py        distâncias rodoviárias (geodésica × tortuosidade)
  agro.py       rampa produtiva de 30 anos, carbono na biomassa e no solo (IPCC Tier 1), emissões agrícolas
  process.py    balanços da usina de extração e da refinaria HEFA
  economics.py  coeficientes de desconto, fluxo de caixa, VPL, TIR, payback, preço mínimo de venda
  model.py      formulação MILP (Pyomo) e chamada ao HiGHS
  pareto.py     otimização lexicográfica e AUGMECON
  report.py     extração da solução, intensidade de carbono, tabelas e gráfico
  run.py        linha de comando
tests/test_model.py
```

## Base por microrregião

**Padrão desde a v0.4:** `data/regions_microrregiao_apta.csv`, gerado por `tools/build_regions_aptidao.py`: pastagem de vigor baixo/médio (MapBiomas Col. 11, 2025) fora da Amazônia Legal, de UCs (exceto APA; `--excluir-apa` para excluir também) e de TIs, e com aptidão de terras (declividade ≤ ondulado, solos aptos pela pedologia IBGE 1:250.000 segundo os critérios do ZARC da macaúba, pedregosidade ≥ 80 cm). Clima (padrão desde a v0.5): municípios aptos no ZARC da macaúba (Portaria SPA/MAPA nº 2/2024; Tábua de Risco do MAPA, *A. aculeata*, sequeiro, risco ≤ 20% na implantação e na produção; `data/raw/zarc_macauba_aptos_risco20.csv`). Use `--zarc data/raw/zarc_macauba_aptos_risco30.csv` para risco ≤ 30% ou `--zarc none` para desligar.

Padrão desde a v0.3: `data/regions_microrregiao_mapbiomas2025.csv` — 400 microrregiões (DTB 2022 do IBGE) com ≥ 20 mil ha de pastagem de vigor baixo (degradação severa) ou médio (intermediária), MapBiomas Coleção 11, ano 2025, obtidas pela API pública da Plataforma MapBiomas (`data/raw/pastagem_vigor_municipio_mapbiomas_c11_2025.csv`, por município). O caso por UF (`data/regions_uf_bolfe2024.csv`) continua disponível via `--regions`.

Para gerar a base a partir de outra fonte (ex.: Atlas das Pastagens/LAPIG):

A rede deste ambiente não acessa o IBGE nem o LAPIG. Para rodar por microrregião:

1. Baixe a tabela municipal de qualidade das pastagens do Atlas das Pastagens (LAPIG/UFG), com áreas de degradação severa e intermediária.
2. Baixe a DTB do IBGE (município → microrregião).
3. Rode `tools/prepare_regions_microrregiao.py` indicando os nomes das colunas (veja o cabeçalho do script).
4. Opcional: informe uma fração apta por município (potencial agrícola A1/A2 sem áreas protegidas, como em Bolfe et al. 2024).

## Limitações desta versão (0.1.0)

- Os parâmetros com status `premissa` no YAML são provisórios e serão substituídos por dados da literatura.
- O caso demonstrativo usa seis UFs (Bolfe et al. 2024). A repartição da demanda entre aeroportos de uma mesma região é uma premissa (ver `data/build_demo_data.py`).
- O modelo é de estado estacionário na maturidade. A rampa produtiva entra nos coeficientes de desconto e nas emissões acumuladas.

## Licença

MIT (ver LICENSE).
