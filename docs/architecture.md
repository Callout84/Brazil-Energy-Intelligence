> **Registro da arquitetura v1.0:** os procedimentos de ETL e treinamento descritos foram preservados. Na v1.1 Electric Aurora, o comando `python run.py` recompila somente o HTML. Consulte [arquitetura visual v1.1](v1_1_architecture.md).

# Arquitetura — Brazil Energy Intelligence v1.0

```text
ONS (CC BY) snapshots horários reais + dicionário
      → validação de cobertura, chaves, unidades e qualidade
      → SQLite (fatos horários / views) → CSVs diários e perfil mensal-horário
      → experimento temporal Python/Scikit-learn → snapshots analíticos
      → HTML+CSS+JS+Plotly estático offline + Excel + notebook Colab
```

As três responsabilidades foram coordenadas sem repetir processamento: engenharia/fontes/SQL; ciência de dados/ML e clima; UX/frontend. A integração usa SQLite central e separa observações reais de previsões e simulações. GeoPandas valida somente a geografia cartográfica. As análises de clima e os modelos não alteram fatos horários.

**Execução:** `python run.py` rejeita alterações inesperadas nos CSVs de histórico e modelos por hash; reutiliza os resultados existentes e recompila o HTML/Excel. `--rebuild-data` reprocessa os snapshots oficiais retidos e `--rebuild-models` repete o experimento com o mesmo corte. Sem redownload no caminho padrão; `src/data_pipeline.py --download-missing` não substitui snapshots por dados posteriores silenciosamente. Não há servidor Python permanente, serviço online ou telemetria.

O dashboard usa somente snapshots derivadas do SQLite, Plotly local licenciado e dados cartográficos locais; Python/SQL não são necessários para abrir o HTML. Filtros de meses mantêm o perfil sazonal ponderado pelos intervalos observados. Não converte dados mensais em dados diários ou cria observações em lacunas.

O arquivo de publicação planejado é `Callout84/Brazil-Energy-Intelligence`. Nenhuma autorização de publicação foi dada.
