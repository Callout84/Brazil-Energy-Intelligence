# Electric Aurora v1.1 — refatoração visual

**Escopo:** tema visual exclusivo, sem modificação de dados reais, fontes, modelos ou lógica analítica. A referência de design “Centro de Controle Energético do Brasil” foi consultada somente para cores, contraste, contornos e organização visual. Não é um ativo incorporado nem uma fonte de dados. A composição existente e a seleção de quatro subsistemas foram preservadas, sem alocar valores do ONS entre UFs.

## Preservação verificável

- O ZIP privado v1.0 original e 85 arquivos internos foram identificados por SHA-256 (`docs/v1_checkpoint.json`). A cópia de trabalho é independente.
- O compilador v1.1 protege **43 arquivos** byte a byte: todo `data/` (inclusive SQLite, Excel, snapshots ONS, modelos, clima e manifestos), `sql/`, `src/`, `vendor/`, ambos os GeoJSON e motor JavaScript de simulação.
- Nove seções analíticas/cartográficas embutidas no HTML são canonicamente idênticas à v1.0 (`docs/v1_payload_hashes.json`). Metadados originais são preservados, alterando somente versão do frontend para 1.1 e adicionando o nome Electric Aurora.
- `scripts/build_frontend.py` lê snapshots da base com URI SQLite `mode=ro` e `PRAGMA query_only=ON`. Nenhuma ETL, coleta, modelagem ou alteração do banco, planilha ou projeções. O manifesto v1.0 em `data/build_manifest.json` permanece original; `docs/v1_1_build_manifest.json` registra a interface atual.
- A função de simulação, o recorte real 2023–2025, projeção retrospectiva jan–mar/2026, comparação climática local de 12 meses e identificação histórica sem telemetria continuam iguais.

## Tema centralizado

Em `frontend/styles.css`, o bloco `:root` contém fundo #070B19, painel #111A31, borda #2C3F64, fonte principal #EAF2FF e tokens de fonte hidro #22D3EE, eólica #A78BFA, solar #FBBF24 e térmica #FB923C; positivo #34D399. `frontend/app.js` lê as variáveis CSS para as cores de Plotly e dos sparklines. Mapa esquemático, setas, legendas e ícones acompanham a estética do tema, não representam categorias reais novas. Transições leves têm respeito a `prefers-reduced-motion`.

## Reprodução e testes

```bash
python -m pip install -r requirements.txt
python run.py
python -m pytest -q
```

O projeto continua estático e offline, com estrutura GitHub Pages pronta. Publicação não autorizada nem executada. Relatórios v1.0 em `docs/v1/`, relatório v1.1 em `docs/validation_report.md`.
