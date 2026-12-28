# Validação — Brazil Energy Intelligence, Electric Aurora v1.1

**Data:** 28/12/2026 · **Escopo:** refatoração visual privada.

## 1. Preservação aprovada

A v1.0 e seu ZIP original foram verificados integralmente (85 arquivos enumerados no manifesto de checksums, mais o próprio manifesto). O SHA-256 do ZIP privado original é `ecaaf88fa2149b3b4eb348b5ee5eb9f0d42b02bf5fec580cbbd81f3473d7ada3`. Nenhum arquivo original foi sobrescrito.

Na cópia v1.1, **43 arquivos protegidos permanecem byte a byte idênticos**, incluindo o núcleo relacional SQLite, dados ONS retidos e derivados, Excel, modelos, previsões, resultados de clima, código Python, consultas SQL, Plotly, GeoJSON original e reparado e simulador JavaScript. Hashes: `docs/v1_checkpoint.json`, `docs/v1_1_build_manifest.json`.

As **nove seções analíticas/cartográficas** do payload HTML foram recalculadas apenas em sua serialização canônica a partir dos snapshots e comparadas com v1.0, com igualdade exata. Somente metadados de versão e nome do tema foram atualizados. SQLite foi aberto em `mode=ro` e `query_only=ON`; não houve ETL, treinamento ou reconstrução do Excel.

Dados reais ONS 2023–2025, 4.384 diárias regionais, 1.096 diárias SIN separadas, 8.768 linhas diárias direcionais de intercâmbio, 360 retroprojeções experimentais e 12 observações climáticas de estudo local são os mesmos. Nenhum valor, agrupamento por UF ou conexão da referência ilustrativa foi transformado em dado. Sem telemetria ao vivo e sem previsões oficiais.

## 2. Validação da interface

- **109 testes Python aprovados** (64 da v1.0 + 43 hashes protegidos + 2 testes de payload/manifesto). Um aviso de plugin externo de teste, sem falhas.
- **44/44 verificações frontend aprovadas** e **41/41** verificações independentes aprovadas no navegador. Suítes parcialmente sobrepostas, não soma de testes únicos.
- Os tokens CSS computados correspondem à paleta solicitada, as cores das quatro classes são iguais em cinco gráficos de composição/pilhas testados, e os quatro sparklines têm preenchimentos em degradê coerentes. Ícones, seleção, contraste, contornos chanfrados e transições leves foram atualizados; preferência de movimento reduzido respeitada.
- Verificação funcional repetida: oito módulos, valores SIN/NE e séries contra SQLite, filtros, mapa com quatro nós e oito direções observadas, zoom e seleção, toque físico e hover real em rota/nó, legenda de fluxo e Plotly, CSV/PNG/JSON, previsões, clima, simulador e responsividade. Zero erros JavaScript/console ou requisições externas nas suítes finais.
- Desktop 1920×1080 e 1280×720, tablet e celular 768×1024/390×844: sem overflow horizontal nos módulos verificados. Na primeira revisão 1280×720, a última linha de fonte da composição do mapa estava cortada; ajustamos somente as proporções CSS compactas e retestamos a visibilidade das quatro linhas; Full HD preservado.

Evidências: `docs/pytest_result.txt`, `docs/frontend_qa.json`, `docs/browser_qa.json`, `tests/qa_frontend.py`, `scripts/qa_release.py`, `assets/qa-*.png`. Os relatórios históricos v1.0 permanecem em `docs/v1/`.

## 3. Assets e entrega

Capa atualizada após a validação funcional com captura real de interface; GIF real 1920×1080, 156 quadros, 12 fps, 13 segundos, com seleção, zoom, filtros, simulador, projeção e CSV. SHA e metadados em `docs/demo_metadata.json`.

**HTML SHA-256:** `3a7a774bbd01069140ed31b6cee11874e1166049b1b38281d5fb22ac0a0d8bd8`.

Comando de reprodução: `python run.py` somente recompila a interface, seguido de `python -m pytest -q`. Os modelos e as planilhas permanecem intactos. Notebook Colab: formato validado e células compiladas; não executado remotamente.

O projeto continua privado, preparado para GitHub Pages. Nenhum repositório remoto ou projeto anterior foi modificado. A autorização de publicação permanece necessária.
