# Leitura analítica — dados históricos ONS (2023–2025)

**Unidade de escopo:** Sistema Interligado Nacional (SIN) conforme série direta ONS, ou um dos quatro subsistemas. Não é todo o balanço energético brasileiro (não inclui necessariamente sistemas isolados nem todos os recursos fora da abrangência reportada). Os resultados abaixo são dados históricos integrados de MWmed horários para MWh, e são passíveis de revisão pela fonte. O agregado SIN não é somado aos quatro subsistemas.

## 1. Carga, geração e variabilidade

| Ano fechado | Carga (TWh) | Geração nas quatro classes (TWh) | Variação carga vs. ano anterior | Proxy hidráulica+eólica+solar | Pico de carga horária média (MWmed) | Data/hora de referência ONS |
|---|---:|---:|---:|---:|---:|---|
| 2023 | 645,66 | 652,75 | — | 88,93% | 101.472,17 | 14/11/2023 14h |
| 2024 | 693,44 | 694,97 | +7,40% | 87,65% | 102.086,33 | 15/03/2024 14h |
| 2025 | 697,37 | 700,41 | +0,57% | 87,24% | 106.148,66 | 26/02/2025 14h |

A carga aumentou em 2024 e permaneceu em crescimento mais moderado em 2025. O pico de 2025 foi superior ao de 2024. O pico significa maior **média horária** registrada no recorte, não pico instantâneo, não capacidade instalada. A variabilidade relativa (desvio padrão populacional / média da carga diária) do SIN foi 8,98%, 7,92% e 8,49%, respectivamente. Não se atribui causalidade ao calendário ou clima sem desenho apropriado.

**Não use geração menos carga como medida de perda, apagão, restrição ou oferta disponível.** Intercâmbios, cobertura, definições operacionais da medição, perdas, armazenamento e fluxos não observados impedem essa interpretação.

## 2. Composição da geração nas quatro classes reportadas em 2025

| Fonte | Energia (TWh) | Participação |
|---|---:|---:|
| Hidráulica | 403,84 | 57,66% |
| Térmica | 89,38 | 12,76% |
| Eólica | 115,36 | 16,47% |
| Solar | 91,83 | 13,11% |

Hidráulica foi a maior classe reportada; eólica e solar foram 29,58% em conjunto. Hidráulica+eólica+solar somam 87,24% das quatro classes. Este é **um indicador proxy das fontes identificáveis como renováveis**, não uma taxa oficial da matriz elétrica ou energética nacional: a classe térmica pode incluir combustível renovável/tecnologias distintas. Toda tabela de geração está em energia (MWh/TWh), não capacidade em MW.

## 3. Diferenças entre subsistemas (2025)

| Subsistema | Carga (TWh) | Participação na soma regional | Proxy hidráulica+eólica+solar da geração regional | CV da carga diária |
|---|---:|---:|---:|---:|
| Norte | 72,81 | 10,44% | 79,90% | 6,67% |
| Nordeste | 116,22 | 16,67% | 96,05% | 6,40% |
| Sudeste/Centro-Oeste | 387,42 | 55,55% | 83,78% | 9,77% |
| Sul | 120,93 | 17,34% | 90,62% | 14,33% |

Sudeste/Centro-Oeste concentrou aproximadamente 55,55% da carga dos quatro subsistemas; Sul teve maior CV relativo dentre eles. São observações descritivas, não avaliação de eficiência geográfica ou disponibilidade. Não atribuímos esses números a estados.

## 4. Intercâmbios históricos

Em 2025, os maiores volumes acumulados na direção observada na série de intercâmbio interno foram Nordeste→Sudeste/CO (~37,17 TWh), Norte→Sudeste/CO (~37,06 TWh), Sudeste/CO→Sul (~27,54 TWh) e Nordeste→Norte (~21,05 TWh). As direções inversas são contabilizadas separadamente a partir do sinal horário validado, sem somar um valor de balanço com fluxos. As setas são esquemáticas: **não** representam linhas físicas, capacidade de transmissão, tráfego instantâneo ou uma garantia de intercâmbio. O documento ONS explicita que a série não abrange o intercâmbio internacional da região Sul com países vizinhos.

## 5. Projeções e clima

Experimento de previsão de carga diária a 90 dias, origem em 31/12/2025 e horizonte jan–mar/2026 *posterior ao recorte de treinamento*, mas não promessa de previsão atual/futura em dezembro de 2026. Resultados de teste temporal e calibração por subsistema em `data/forecast_metrics.csv` e [metodologia](methodology.md).

A investigação climática usa apenas 12 meses de precipitação da estação convencional Mirante de Santana (São Paulo) em 2024 comparando com agregados de Sudeste/Centro-Oeste. Correlações descritivas sem controle de sazonalidade, dependência serial ou representatividade espacial. Não são evidência causal ou um modelo hidrológico. Leia [clima](climate.md).
