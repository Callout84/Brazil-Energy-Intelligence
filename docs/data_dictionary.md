# Dicionário de dados — Brazil Energy Intelligence v1.0

A fonte elétrica é o ONS e o recorte contém dados históricos verificados, não sintéticos. A origem e as modificações estão detalhadas em [sources.md](sources.md); dicionários oficiais PDF/JSON em `data/raw/`.

## Base relacional (SQLite: `data/energy.sqlite`)

| Objeto | Granularidade e chaves | Campos / conteúdo |
|---|---|---|
| `dim_subsystem` | `subsystem_id` único | N Norte, NE Nordeste, SE Sudeste/Centro-Oeste, S Sul e SIN total da fonte; `is_rollup` = 1 somente para SIN. |
| `dim_date` | `date` único, ISO YYYY-MM-DD | `month` YYYY-MM, `year`, `weekday` 0=segunda, `expected_hours`=24 no recorte. |
| `dim_corridor` | (origin, destination) | Quatro pares internos observados com orientação de referência. |
| `fact_hourly` | (subsystem_id, timestamp), 1 h, 131.520 linhas | `timestamp` data/hora ONS sem conversão, `date`, `hour` 0–23; `load_mw`, `hydro_mw`, `thermal_mw`, `wind_mw`, `solar_mw`, `net_interchange_mw` em MWmed, e `source_file`. |
| `fact_interchange_hourly` | (origin, destination, timestamp), 1 h, 105.216 linhas | Data/hora ONS, `signed_flow_mw` MWmed assinados conforme par de referência, `source_file`. |
| `source_provenance` | `file_name` | URL, data de coleta, SHA-256 dos bytes originais, tamanho e licença de cada snapshot. |
| `etl_quality` | (dataset, year, item) | Resultados de auditoria dos arquivos, reconciliacões regionais/nacionais e saldos de intercâmbio. |
| `v_daily` | (date, subsystem_id), 5.480 linhas | Indicadores diários abaixo (quatro subsistemas + agregado SIN separado por filtro). |
| `v_hourly_profile` | (month, subsystem_id, hour), 4.320 linhas | Perfil horário mensal de carga, média, pico e contagem. |
| `v_interchange_daily` | (date, origin, destination), 8.768 linhas | Fluxo bruto direcional diário, oito sentidos dos quatro pares. |
| `v_load_weekly_comparison` | (date, subsystem_id) | Comparação com a carga de sete dias anteriores via função SQL de janela. |

Indices em `fact_hourly(date,subsystem_id,hour)` e `fact_interchange_hourly(date,origin,destination)`; FKs validadas. Todos os timestamps únicos por chave. O agregado SIN divulgado pela fonte não deve ser somado às linhas regionais. A etiqueta raw de SE no arquivo de intercâmbio é "SUDESTE"; mapeamos pelo código SE, que no balanço representa "SUDESTE/CENTRO-OESTE".

## Exportações SQL para aplicação

### daily.csv / national_daily.csv

| Campo | Unidade ou significado |
|---|---|
| date | Data de referência ONS, YYYY-MM-DD. |
| subsystem_id | Código N, NE, SE, S em daily.csv; SIN exclusivamente em national_daily.csv. |
| subsystem | Etiqueta do subsistema elétrico, nunca UF. |
| observed_hours | Número de registros horários presentes no dia. |
| expected_hours | 24 no recorte 2023–2025, inclusive bissexto. |
| load_mwh | Carga diária em MWh, integração dos valores verificados de MWmed por intervalo de 1h; nulo se não houver 24 valores de carga válidos. |
| hydro_mwh, thermal_mwh, wind_mwh, solar_mwh | Energias diárias por fonte (MWh), mesmas regras de cobertura por variável. |
| generation_mwh | Soma das quatro energias de geração quando as quatro estão completas, nulo caso contrário. |
| peak_load_mw / min_load_mw | Maior/menor média horária de carga verificada (MWmed) entre as 24 horas completas; não é pico instantâneo ou capacidade. |
| load_mean_mw | Média das 24 cargas horárias válidas (MWmed), igual a load_mwh/24h em dia completo. |
| peak_hour | Hora de referência ONS (0–23) do maior valor horário médio. Empates: primeira hora. Não converter para UTC sem metadado explícito. |
| net_interchange_mwh | Integração diária do saldo informado pelo ONS, exportador positivo; não é fluxo bruto nem saldo físico de todos os corredores modelados. |
| complete_day | 1 se presentes 24 registros e todos os valores de carga e quatro fontes; senão 0. Medidas diárias incompletas permanecem nulas, sem imputação. |

O pico nacional é extraído de `national_daily.csv` (máximo de cada série SIN). Não some máximos regionais. A matriz da geração observada é a fração de cada uma das quatro fontes no total dessas fontes. Renováveis nesta classificação são hidráulica + eólica + fotovoltaica; térmica é categoria agregada do ONS, pode conter biomassa e outras fontes, logo a parcela não-térmica é um indicador destas três fontes, **não** classificação completa de renovabilidade da fonte térmica.

### hourly_profile.csv / national_hourly_profile.csv

| Campo | Significado |
|---|---|
| month | YYYY-MM |
| subsystem_id | N/NE/SE/S ou SIN, em arquivos separados |
| hour | Hora de referência ONS, 0–23 |
| avg_load_mw | Média dos valores horários válidos naquela hora do mês (MWmed) |
| n_intervals | Número de valores válidos que compõem a média, não é número de dias inventados |
| peak_load_mw | Máximo horário médio observado naquele grupo |

Para combinar meses, ponderar as médias por n_intervals, nunca média simples dos meses. A seleção temporal por mês completo evita aparente filtro diário num agregado mensal. Para períodos parciais, recalcular a partir de `fact_hourly`.

### interchange_daily.csv

| Campo | Significado |
|---|---|
| date | Data de referência ONS |
| origin / destination | Códigos elétricos no sentido **efetivo** daquele fluxo, não localização geográfica de usina |
| flow_mwh | Soma dos valores horários positivos em cada sentido convertido para MWh; nulo se dia/corredor incompleto |
| observed_hours / expected_hours / complete_day | Contagem de horários do par de referência, expectativa 24 e completude |

As duas direções de um par podem apresentar fluxo no mesmo dia em horários diferentes. A soma indiscriminada de sentidos não representa saldo líquido. Não usar para inferências sobre linhas físicas, limites de transmissão ou intercâmbio internacional não observado.

### data_quality.csv

Auditoria reproduzível: `dataset`, `year`, `item`, `value`. Registra volume de linhas, ausências, duplicatas, contagem de nulos, discrepância máxima entre total SIN e soma dos subsistemas e diferenças por região entre saldo doméstico reconstituído e saldo de intercâmbio da base de balanço. A diferença no Sul é preservada, veja sources.md. Manifestos guardados em `data/data_manifest.json` (contagens, hashes CSVs, integridade) e `data/raw/snapshot_manifest.json` (proveniência dos brutos). Tabelas derivadas que eventualmente forem anexadas por modelos/Excel não substituem fatos, views ou fontes históricas.
