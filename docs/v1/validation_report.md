# Relatório de validação — Brazil Energy Intelligence v1.0

**Data de execução:** 28/12/2026 | **Estado:** projeto privado, preparado para publicação estática, sem publicação.

## 1. Dados reais e governança

- Balanço horário e intercâmbio ONS, 2023–2025, CC BY conforme catálogos, snapshots originais compactados sem alteração e hashes em `data/raw/snapshot_manifest.json`. 131.520 registros do balanço (105.216 regionais + 26.304 SIN diretamente reportado) e 105.216 registros dos quatro pares de intercâmbio. Todos os 1.096 dias × 5 séries têm 24 horas observadas; zero chaves duplicadas/nulos nos campos verificados e zero lacunas horárias no recorte.
- 4.384 linhas diárias de quatro subsistemas, 1.096 diárias do SIN separado, 4.320 perfis mês–hora (incluindo SIN), 8.768 linhas diárias de fluxo por direção. Integração de potência média por 1 h verificada; MWh não são capacidade instalada. A soma regional coincide com o SIN reportado dentro das diferenças de arredondamento (máximo ~0,005 MWmed horário). Pico nacional verdadeiro usa série SIN coincidente, não soma de picos regionais. Nenhum dado sintético é introduzido na série histórica.
- Fluxos verificados por sinais e agregações; diferenças do Sul não imputadas (intercâmbio internacional não é coberto pelo arquivo interno). Mapa não contém trajetórias físicas, posições de usinas ou atribuição de valores a UFs.
- ANEEL, EPE, INMET pesquisados; sem JOINs incompatíveis ou mistura de unidades. Os 12 valores mensais da precipitação de Mirante de Santana (fonte INMET) suportam somente estudo exploratório de mesma época com a série agregada SE/CO. A licença específica de redistribuição do banco INMET amplo não foi estabelecida: não distribuímos esse banco. Limitações e fontes em `docs/sources.md`, `docs/climate.md`.
- GeoPandas validou 27 geometrias e CRS EPSG:4326; uma autointerseção GO foi reparada apenas na cópia cartográfica de exibição, com contorno final válido; snapshots ONS inalterados.
- SQLite original preservou seus fatos e views; a integração acrescentou tabelas analíticas derivadas. Hash da etapa base em `data/data_manifest.json` e do banco final em `data/build_manifest.json`. Excel e HTML gerados dos mesmos snapshots e conferidos nos testes.

## 2. Testes de dados, estatística e integração

**64 testes Python aprovados** (15 de dados/SQL, 27 analíticos e 22 de integração/release), sem falhas. Há um aviso de depreciação de plugin externo anyio. Ver `docs/pytest_result.txt`.

- Dados: hashes dos CSVs ONS, integridade e chaves SQLite, reconstrução das agregações horários→diário e picos, reconciliação dos fluxos, cobertura, distinção SIN e subsistemas e teste de lacuna não imputada.
- Modelos: previsões diárias MWh; bloco desenvolvimento abr–jul/2025, calibração jul–out, holdout out–dez/2025, horizonte experimental de 90 dias jan–mar/2026 após corte 31/12/2025. 360 projeções, 36 grupos de métricas, 3.240 observações de avaliação; escolha por RMSE desenvolvimento, 12 perturbações futuras para testar vazamento, calibração sem holdout. Cobertura marginal alvo 90%, empírica em holdout: N 94,44%, NE 93,33%, SE 81,11%, S 75,56%; não garantia.
- Simulador: 109 cenários comparados Python/JavaScript, hipóteses contábeis, energia conservada na substituição e parâmetros inválidos rejeitados. Não simula despacho físico, limites, custos reais ou confiabilidade.
- Clima: 12 valores mensais, joins por mês, Pearson e Spearman conferidos, não causalidade; sem usar clima no forecast.
- Integração: dados embutidos HTML, SQLite e CSV iguais campo a campo, Excel com cabeçalhos e quantidades conciliados, hashes e geografia verificados, sem scripts externos. Notebook nbformat e células compiladas localmente; Colab remoto não executado.

## 3. QA do navegador

**43/43 verificações frontend aprovadas** e **35/35 verificações independentes aprovadas** em navegador Chromium offline, sobre o mesmo HTML final. As suítes se sobrepõem e não representam 78 verificações únicas.

- Navegação real nos oito módulos, seleção de período/subsistema, KPI, deltas e séries reconciliadas com SQLite. No recorte NE jan–mar/2024, exportação CSV real conciliada campo a campo (91 linhas × 17 colunas); PNG e cenário JSON baixados e validados. Heatmap com 72 células comparadas; composição, fluxo, forecast e clima conferidos.
- Mapas: 27 formas de referência, quatro nós elétricos em posição esquemática; oito direções observadas no recorte padrão, volumes e filtros conferidos contra SQL. Zoom, quatro camadas, legenda de fluxo com ocultação e restauração reais, tooltip por mouse e toque físico em fluxo/nó e seleção do nó sincronizada. Problema de sobreposição de rotas em nós detectado na primeira revisão, corrigido e testado novamente.
- Projeção: 90 valores por subsistema, bandas marginais só em seleção regional; SIN soma previsões centrais e não exibe intervalo agregado não validado. Sem alegação de previsão atual, certeza operacional ou causalidade.
- Simulador, navegação e controles em Full HD 1920×1080, tablet 768×1024 e celular 390×844, sem overflow horizontal nos módulos verificados. Não houve solicitação remota, erro JavaScript ou console na suíte independente final. Objetivo de compreensão rápida é design, não teste cronometrado com usuários.
- Scripts e evidências: `scripts/qa_release.py`, `docs/browser_qa.json`, `tests/qa_frontend.py`, `docs/frontend_qa.json`, capturas em `assets/`.

## 4. Reprodução

```bash
python -m pip install -r requirements.txt
python run.py
python -m pytest -q
python -m playwright install chromium
python scripts/qa_release.py
```

O caminho padrão reaproveita dados e modelos por hash. As fontes originais permitem reprocessamento indicado sem redownload. As regras temporais e limitações estão documentadas.

## 5. Entrega e limites

Capa original 1600×900 com captura real do dashboard. GIF real em Full HD 1920×1080, 156 quadros, 12 fps, 13 segundos; demonstra camadas, zoom, filtros, simulador, projeção e CSV. Metadados e SHA em `docs/demo_metadata.json`. O pacote ZIP inclui os dados ONS retidos, SQLite, notebook, scripts, documentos e testes.

O HTML funciona localmente, sem servidor Python ou requisição externa. Não foram testados Colab remoto, Power BI Desktop, GitHub Pages público, operação da rede real ou integração de capacidade instalada por usina. O endereço planejado `Callout84/Brazil-Energy-Intelligence` não foi criado nem publicado; aguarda autorização de Hewerson. Os demais projetos foram preservados.

**SHA-256 HTML final:** `5176661e515eddf4a577892782ea8677871555ff10a31b8414a8a9d5539477bf`
