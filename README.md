# Brazil Energy Intelligence

![Capa do Brazil Energy Intelligence](assets/cover.png)

**Future Intelligence · Energy Analytics & Data Science · Electric Aurora v1.1**

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-4479A1?style=flat-square)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-3F4F75?style=flat-square&logo=plotly&logoColor=white)
![GeoPandas](https://img.shields.io/badge/GeoPandas-139C5A?style=flat-square)
![Scikit-learn](https://img.shields.io/badge/Scikit--learn-F89939?style=flat-square&logo=scikitlearn&logoColor=white)
![HTML5](https://img.shields.io/badge/HTML5-E34F26?style=flat-square&logo=html5&logoColor=white)
![Dados históricos](https://img.shields.io/badge/Dados-Hist%C3%B3ricos%20ONS-0E7490?style=flat-square)
![IA assistida](https://img.shields.io/badge/Desenvolvimento-Assistido%20por%20IA-7C3AED?style=flat-square)

## Sobre o projeto

Plataforma educacional de inteligência energética que integra **engenharia de dados, SQL, análise exploratória, geoprocessamento, séries temporais e Machine Learning** para estudar a geração, a carga e os intercâmbios do Sistema Interligado Nacional (SIN).

A versão Electric Aurora apresenta uma central de controle futurista em HTML, com visualizações interativas e identidade azul-obsidiana, ciano, violeta e âmbar.

> **Dados históricos reais do ONS, de 2023 a 2025.** Projeções e cenários são experimentos educacionais, não telemetria ao vivo, previsões oficiais ou recomendações operacionais. O escopo não equivale à matriz energética de todo o Brasil.

## Dashboard interativo

![Demonstração do Energy Control Center](assets/demo.gif)

**[Arquivo HTML do dashboard](index.html)** — baixe o projeto e abra o arquivo no navegador. Funciona offline, sem servidor Python ativo.

**[⚡ Acessar dashboard interativo no GitHub Pages](https://callout84.github.io/Brazil-Energy-Intelligence/)** — publicado e validado sem autenticação.

## Dados e cobertura

| Dimensão | Cobertura |
|---|---:|
| Período histórico | Jan/2023 – Dez/2025 |
| Dias analisados | 1.096 |
| Registros horários de balanço energético | 131.520 |
| Registros horários de intercâmbio | 105.216 |
| Subsistemas elétricos | 4 + agregado SIN separado |
| Projeções experimentais | 360 pontos (90 dias × 4 subsistemas) |

**Fontes:** [ONS — Balanço de Energia nos Subsistemas](https://dados.ons.org.br/dataset/balanco-energia-subsistema), [ONS — Intercâmbios entre Subsistemas](https://dados.ons.org.br/dataset/intercambio-nacional), INMET (estudo climático exploratório) e Natural Earth (geometria de referência).

A documentação do projeto registra coleta, atribuição e licenças. ANEEL e EPE foram pesquisados, mas suas bases não foram combinadas indevidamente com as séries principais.

## Resultados da análise

Indicadores calculados a partir da série nacional do SQLite (sem duplicar o agregado SIN com os subsistemas):

| Indicador | 2023 | 2024 | 2025 | Δ 2025/2024 |
|---|---:|---:|---:|---:|
| Carga acumulada | 645,66 TWh | 693,44 TWh | 697,37 TWh | +0,57% |
| Geração nas quatro fontes | 652,75 TWh | 694,97 TWh | 700,41 TWh | +0,78% |
| Pico de carga média horária | 101,47 GWmed | 102,09 GWmed | 106,15 GWmed | +3,98% |
| Hidráulica + eólica + solar* | 88,93% | 87,65% | 87,24% | −0,41 p.p. |

\* Participação dessas três classes na geração das quatro fontes reportadas, não uma taxa oficial de renovabilidade nacional. A classe térmica pode incluir fontes renováveis.

**Insight:** a carga acumulada cresceu 7,40% em 2024 e 0,57% em 2025. Apesar da desaceleração do crescimento anual, o pico de carga média horária subiu 3,98% em 2025. Assim, a energia acumulada e os picos horários precisam ser avaliados conjuntamente; essa diferença, isoladamente, não indica escassez ou risco de apagão.

**Pontos de atenção para investigação:**

- Quais horários e meses concentram os maiores picos? Cruzar perfil horário, sazonalidade e subsistemas.
- Como a composição da geração varia regionalmente? Cruzar fontes, meses, carga e intercâmbios registrados.
- Onde os modelos de previsão apresentam maior incerteza? Comparar erros e cobertura das faixas por subsistema.

## Módulos analíticos

- **Visão executiva:** mapa esquemático do SIN, indicadores, intercâmbios históricos e tendências.
- **Matriz e demanda:** composição das fontes, evolução, picos e sazonalidade.
- **Território:** fluxos direcionais observados, zoom e filtros por subsistema.
- **Projeções e clima:** modelos comparados, métricas de erro e estudo exploratório climático.
- **Simulador:** cenários hipotéticos de demanda e substituição de geração térmica por eólica e solar.
- **Governança:** qualidade, fontes, metodologia e limitações.

O painel integra oito módulos, filtros sincronizados, gráficos Plotly, tooltips, seleção por mouse e toque e exportações CSV, PNG e JSON.

## Arquitetura e ciência de dados

```mermaid
flowchart LR
    A["ONS · Dados históricos"] --> B["Python · ETL · Pandas"]
    B --> C["SQLite · SQL"]
    C --> D["Estatística · ML"]
    C --> E["CSV · Excel"]
    C --> F["HTML · CSS · JS · Plotly"]
    D --> F
    F --> G["Energy Control Center"]
```

**Machine Learning:** comparação entre baselines sazonais de 7 e 364 dias e regressão Ridge de calendário. A seleção utiliza janelas cronológicas de desenvolvimento, calibração e teste independente, com avaliação por MAE e RMSE.

A projeção de jan–mar/2026 é retrospectiva, a partir do corte de 31/12/2025. Não foi confrontada com observações de 2026. No teste independente, a cobertura das faixas experimentais de SE/CO (81,11%) e Sul (75,56%) ficou abaixo do alvo de 90%, evidenciando limitações do método.

## Execução local

Após extrair o pacote completo, execute na pasta do projeto:

```bash
python -m pip install -r requirements.txt
python run.py
python -m pytest -q
```

Abra `index.html`. A v1.1 recompila a interface a partir do SQLite preservado, sem reconstruir os dados ou treinar novamente os modelos.

[Notebook compatível com Google Colab](notebooks/Brazil_Energy_Intelligence_Colab.ipynb)

## Validação e documentação

O relatório da v1.1 registra **109 testes Python aprovados, 44/44 verificações frontend e 41/41 verificações independentes de navegador** (suítes parcialmente sobrepostas), incluindo filtros, mapa, responsividade, simulações e preservação dos arquivos analíticos.

- [Análise dos resultados](docs/analysis.md) · [Metodologia](docs/methodology.md) · [Dicionário de dados](docs/data_dictionary.md)
- [Fontes e licenças](docs/sources.md) · [Arquitetura Electric Aurora](docs/v1_1_architecture.md)
- [Relatório de validação](docs/validation_report.md) · [Integração Excel / Power BI](docs/integration.md)

**Limitações:** os intercâmbios são agregados históricos, não trajetórias de linhas físicas. MWmed e MWh representam grandezas distintas, e a diferença entre geração e carga não mede perdas ou déficit. O estudo climático local não permite inferência causal. Além da validação local/offline, o GitHub Pages público foi validado sem autenticação: [11/11 verificações aprovadas](docs/public_pages_qa.json), incluindo filtros, CSV, mapa, simulador e responsividade. A execução remota no Colab ainda depende de confirmação.

## Sobre o autor

**Hewerson Francelino — Estudante de Data Science na Alura**

Sou iniciante na área de dados, em transição de carreira e em busca da minha primeira oportunidade profissional. Ainda não possuo ensino superior e pretendo ingressar futuramente na faculdade.

Este projeto integra minha jornada de aprendizado. Participei da concepção, definição dos objetivos e acompanhamento do desenvolvimento, utilizando inteligência artificial como ferramenta de apoio à automação, engenharia de dados, implementação, análise, testes e documentação.

Parte significativa da implementação técnica contou com assistência de IA. Meu objetivo é continuar estudando, compreender as metodologias e evoluir para atuar como Analista de Dados, Analista de BI ou Cientista de Dados Júnior.

**[Meu portfólio no GitHub](https://github.com/Callout84)**

*Projeto educacional independente, sem vínculo ou chancela do ONS, ANEEL, EPE ou INMET. Os dados de terceiros preservam suas licenças e atribuições documentadas.*
