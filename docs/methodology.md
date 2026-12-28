# Metodologia analítica — Brazil Energy Intelligence v1.0

Projeto educacional com dados históricos verificáveis do Operador Nacional do Sistema Elétrico (ONS). Não representa telemetria ao vivo, uma operação de rede ou projeção oficial. A v1.0 analisa o recorte fechado de 01/01/2023 a 31/12/2025. Cenários e previsões experimentais são separados das observações.

## Grandezas e agregações

O dado horário do balanço ONS registra carga e geração por fonte em MW médios (MWmed). Energia no intervalo em MWh = MWmed × duração em horas; como os intervalos validados da base são horários de uma hora, a soma dos valores horários produz MWh. Não somar MWmed de instantes distintos para obter potência. A média do dia = MWh / 24 h (MWmed), somente em dias completos. O pico de carga de um subsistema é o maior valor de carga média horária no recorte, não pico instantâneo. Pico simultâneo SIN exige somar valores dos quatro subsistemas na mesma hora e tomar o máximo, e não somar picos individuais; ver tabela nacional SQL. Séries mensais e totais de energia somam os dias elegíveis; o perfil hora × mês agrega a média dos intervalos e informa sua contagem.

A geração analisada é a soma das quatro classes ONS (hidráulica, térmica, eólica, solar). A participação H/E/S é 100 × (hidráulica + eólica + solar) / soma das quatro classes. É a participação das três fontes identificadas, não a participação de toda geração renovável brasileira; a classe térmica pode abranger tecnologias renováveis/biomassa e outras modalidades que a granularidade não distingue. A matriz deste painel é a geração registrada pelo ONS, não capacidade instalada, matriz energética de toda economia ou uma medida oficial de geração distribuída. Não converter potência instalada MW em MWh sem observar horas e fator de capacidade. Variação percentual usa dois períodos comparáveis, e uma base nula não define porcentagem. A dispersão temporal é descritiva, sem extrapolação para risco sistêmico.

Diferença entre geração das quatro classes e carga é uma diferença contábil descritiva. **Não** equivale a apagão/déficit, perda, reserva operacional, sobra comercial ou intercâmbio. As conexões elétricas, quando exibidas, utilizam a fonte separada de intercâmbio ONS e sua direção validada; são fluxos esquemáticos históricos de subsistemas, não linhas físicas nem localização de usinas. Não atribuir resultados de subsistemas a cada UF. Cobertura, fonte e data de corte ficam explícitas.

## Projeção retrospectiva experimental da carga

Prever carga diária (MWh/dia), por subsistema N, NE, SE e S; apenas dias completos validados (24 intervalos, sem imputação). Três modelos simples predefinidos e avaliados sobre os mesmos dias comparáveis:

1. **Sazonal semanal de 7 dias:** repete a última semana conhecida em relação à origem fixa para todo o horizonte.
2. **Sazonal anual de 364 dias (52 semanas):** usa o dia equivalente da semana do ano anterior. Essa escolha mantém o dia da semana, não garante a mesma data/festa do calendário.
3. **Ridge calendário** (scikit-learn), regularização L2 alfa=3, regressão linear da carga contra tendência em anos, três harmônicas seno/cosseno anuais e indicadores de dia da semana. São preditores calendários conhecidos na origem; sem clima, feriados destacados ou dados futuros observados. Predição negativa truncada em zero. Não há tuning de hiperparâmetros na validação.

As três janelas cronológicas **disjuntas de 90 dias** terminam em 2025-12-31: desenvolvimento de 06/04 a 04/07/2025, calibração de 05/07 a 02/10/2025, holdout de 03/10 a 31/12/2025. Cada janela tem uma única origem no dia precedente; a previsão dos 90 dias completos usa exclusivamente dados observados até essa origem. O treino é expandido a partir de janeiro/2023 em cada nova origem, como uma atualização operacional. Observações de uma janela anterior podem estar disponíveis na origem seguinte, mas nenhuma observação posterior à origem da janela participa daquela previsão. Não há validação aleatória. Métricas: MAE = média do erro absoluto e RMSE = raiz da média do erro quadrático, ambos em MWh/dia. Seleciona-se por menor RMSE na janela de **desenvolvimento**, separadamente para cada subsistema; nem calibração nem holdout escolhem o vencedor. Métricas de concorrentes no holdout são diagnósticas e não autorizam trocar retrospectivamente o modelo.

Faixa experimental marginal: tomar o erro absoluto de cada modelo na janela de calibração, ordenar e selecionar a ordem estatística de índice ceil((n+1) × 0,90), limitada a n. Aplica-se o raio empírico simétrico em cada dia projetado, truncando o limite inferior em zero. Cobertura empírica percentual é avaliada na janela holdout totalmente posterior à calibração; não mostramos cobertura autocertificada da calibração. Essa é uma **faixa experimental** de erro marginal diário por subsistema; dependência temporal, mudanças de regime e sazonalidade invalidam garantias de cobertura. Não somar limites para obter banda do SIN, nem interpretar uma sequência inteira de 90 dias como intervalo conjunto de 90%. Quando exibido, agregado de previsões pontuais é soma das pontuais, sem banda agregada.

### Resultados selecionados — holdout 90 dias por subsistema

| Subsistema | Vencedor no desenvolvimento | MAE (MWh/dia) | RMSE (MWh/dia) | Cobertura marginal observada (alvo 90%) |
|---|---|---:|---:|---:|
| N | Sazonal 7 dias | 7.165,16 | 11.032,05 | 94,44% |
| NE | Ridge calendário | 22.675,36 | 25.168,57 | 93,33% |
| SE/CO | Sazonal 364 dias | 61.592,25 | 82.573,09 | 81,11% |
| S | Sazonal 364 dias | 28.649,25 | 35.964,11 | 75,56% |

Cobertura SE/CO e S ficou **abaixo** do alvo ilustrativo. Sem garantia de ocorrência ou desempenho futuro. A previsão entregue de 01/01 a 31/03/2026 (360 subsistema-dia) foi construída como se estivéssemos no corte de 31/12/2025, com modelo selecionado e treino nas observações até esse corte. Como esta versão é elaborada posteriormente a março/2026, trata-se de **projeção retrospectiva experimental a partir do corte**, não previsão do futuro a partir da data atual. Não há observações 2026 na base principal usadas para confirmar essa projeção. Raio de calibração anterior é mantido na previsão final. Os resultados de todas as 36 combinações modelo × subsistema × janela e 3.240 observação-previsão estão em `data/forecast_metrics.csv` e `data/forecast_backtest.csv`; `data/forecast_daily.csv` contém apenas previsões dos selecionados. `data/forecast_manifest.json` registra critérios e datas. Reproduzir: `python src/analytics.py` (usa daily.csv).

## Simulador de demanda e diversificação

Cenário **hipotético**, contabilização de energia de um dia médio do recorte selecionado, sem otimização da rede. Base: médias diárias de energia da carga e de cada fonte. Para SIN, somar os subsistemas do mesmo dia, depois dividir pelos dias elegíveis (unitário por dia, e não média de quatro subsistemas). Entradas não negativas em MWh/dia; sliders:
* variação da carga d em [-20, 20] %;
* substituição de energia da classe térmica r em [0, 100] %;
* divisão eólica do montante substituído w em [0, 100] %, o restante é solar.

Carga-cenário = carga × (1 + d/100); energia térmica substituída T = térmica × r/100. Hidráulica permanece; térmica-cenário = térmica − T; eólica-cenário = eólica + T × w/100; solar-cenário = solar + T × (1 − w/100). A soma de geração é conservada (tolerância numérica); apenas composição e carga variam. Participação de H/E/S segue a definição acima. Não implica que a térmica seja toda fóssil, não calcula emissões, não garante potência/capacidade, reserva, segurança de suprimento, despacho viável ou efeito causal. O saldo de geração registrada menos carga continua diferença descritiva, não intercâmbio ou déficit. O cenário não é aplicado às séries históricas nem ao modelo preditivo. Reconciliado via funções equivalentes Python `simulate_energy` e JS `simulateEnergy`.

## Clima

Comparação exploratória independente com doze fatos mensais reais publicados pelo INMET (precipitação local da estação convencional Mirante de Santana em São Paulo em 2024), associados às médias diárias mensais ONS SE/CO. Pearson e Spearman sem ajuste de sazonalidade e sem inferência causal. Uma estação não representa bacia ou todo subsistema. Ver `docs/climate.md`; clima não entrou no treino da projeção.
