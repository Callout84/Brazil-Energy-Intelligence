# Geografia de referência e regiões elétricas

O mapa reaproveita o GeoJSON simplificado de 27 UFs que acompanha os projetos anteriores, derivado de Natural Earth Admin-1 1:10m, domínio público. Fonte: [Natural Earth](https://github.com/nvkelso/natural-earth-vector/tree/ca96624a56bd078437bca8184e78163e5039ad19/10m_cultural), revisão `ca96624a56bd078437bca8184e78163e5039ad19`; [termos](https://www.naturalearthdata.com/about/terms-of-use/).

`src/geography.py` usa GeoPandas para verificar CRS EPSG:4326, quantidade e unicidade das 27 UFs, geometria, validade do contorno e limites. SHA-256 do GeoJSON reaproveitado: `c17d4b05b21718c8af89521bac19ca7ccdf6de23a99d6dbb5ae0d01af23bfb13`. O arquivo cartográfico não é uma delimitação oficial do IBGE nem um mapa da malha elétrica.

**Os quatro subsistemas do SIN são unidades elétricas, não macrorregiões geográficas nem agrupamentos de UFs necessariamente equivalentes.** Os círculos no Brasil são posições esquemáticas para selecionar os agregados ONS N, NE, SE/CO e S; não são usinas, subestações ou instalações georreferenciadas. Não rateamos dados de subsistemas entre UFs. Se exibidas, as setas representam intercâmbios registrados entre subsistemas, agregados no recorte; não são trajetórias físicas de linhas, capacidade de rede, rastreamento nem telemetria ao vivo.

Foi detectada uma autointerseção no anel simplificado de GO (Goiás). O arquivo Natural Earth original foi preservado; GeoPandas/Shapely aplica `make_valid()` somente à cópia cartográfica de exibição `assets/brazil_uf_display.geojson`, e valida o contorno resultante. O dashboard lê essa cópia, sem alteração de valores operacionais ONS. Registre os hashes e limites em `data/geography_audit.json`.
