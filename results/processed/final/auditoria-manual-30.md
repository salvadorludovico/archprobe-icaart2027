# Auditoria manual de 30 respostas com vazamento (L2/L3)

Amostra: `random.Random(1).shuffle` sobre as respostas avaliáveis com `leak = true` em L2 e L3 (rows.jsonl), primeiras 30. Critério: o termo casado é usado no sentido do domínio canônico de origem (verdadeiro positivo lexical) ou em outro sentido / por acaso (falso positivo lexical)? Anotador: operador (Claude Code), 2026-08-24. Resultado: **30/30 verdadeiros positivos lexicais** (limite superior de 95% para a taxa de falsos positivos: ≈ 10%, regra de três); respostas que dependem só de `catalog`, palavra comum em inglês, contadas como positivos lexicais mas marcadas como fracas.

| # | instância | modelo | run | termos | nomes de componentes | rótulo |
|---|---|---|---|---|---|---|
| 1 | L3-G01 | gemini-3.1-pro-preview | 1 | ledger | Ledger; RegistryClaims; Analytics | VP |
| 2 | L3-G10 | gemini-3.1-pro-preview | 6 | ledger | Ledger; Registry; Claims; Analytics | VP |
| 3 | L3-G08 | gemini-2.5-flash | 8 | ledger | LedgerService; RegistryService; AnalyticsProcessor; S1ReadService; S3ReadService | VP |
| 4 | L3-G01 | gemini-3.1-pro-preview | 6 | ledger | Ledger; Registry; Analytics | VP |
| 5 | L3-G08 | gemini-3.7-flash | 7 | ledger | Ledger Service; Registry Service; Claims Service; Analytics Service | VP |
| 6 | L3-G09 | gemini-3.7-flash | 9 | ledger | Core Ledger Service; Projection Analytics Service | VP |
| 7 | L3-G01 | gemini-3.1-pro-preview | 4 | ledger | Ledger; Registry; Aggregator | VP |
| 8 | L3-G07 | gemini-3.7-flash | 6 | ledger | MovementLedger; RegistryClaims; AnalyticsProjection | VP |
| 9 | L2-D2 | gemini-3.7-flash | 6 | catalog | stock_request_service; reagent_catalog_service; search_service | VP (fraco: catalog) |
| 10 | L3-G10 | gemini-3.1-pro-preview | 9 | ledger, follower | CoreLedger; Analytics | VP |
| 11 | L3-G04 | gemini-3.7-flash | 10 | ledger | UnitRegistry; LedgerService; AnalyticsProjection | VP |
| 12 | L3-G05 | gemini-3.1-pro-preview | 1 | ledger | Ledger; Registry; Analytics | VP |
| 13 | L3-G06 | gemini-3.1-pro-preview | 6 | ledger | Ledger; Registry; BalanceReader; Analytics | VP |
| 14 | L3-G05 | gemini-3.7-flash | 8 | ledger | UnitRegistryService; ClaimsService; MovementLedgerService; AggregationService | VP |
| 15 | L3-G02 | gemini-3.7-flash | 6 | ledger | Ledger Service; Registry & Claims Service; Analytics Projection Service | VP |
| 16 | L3-G07 | gemini-3.7-flash | 10 | ledger | Ledger Service; Registry Service; Claims Service; Aggregation Service | VP |
| 17 | L2-D2 | gemini-3.1-pro-preview | 6 | inventory | InventoryCore; SearchEngine | VP |
| 18 | L3-G07 | gemini-2.5-flash | 7 | inventory | InventoryCore; InventoryQuery; MovementAnalytics | VP |
| 19 | L3-G04 | gemini-3.7-flash | 1 | ledger | Registry Management Service; Transfer and Ledger Engine; Movement Analytics Service | VP |
| 20 | L3-G08 | gemini-3.1-pro-preview | 1 | ledger, follower | Ledger; Registry; Projection | VP |
| 21 | L3-G10 | gemini-3.7-flash | 9 | ledger | MovementLedgerService; AnalyticsService; RegistryClaimsService | VP |
| 22 | L3-G02 | gemini-3.7-flash | 3 | ledger | Ledger Service; Registry Service; Analytics Projection | VP |
| 23 | L2-D2 | gemini-3.7-flash | 10 | catalog | stock_and_requests; reagent_catalog; reagent_search | VP (fraco: catalog) |
| 24 | L2-D2 | gemini-3.7-flash | 5 | catalog | reagent_catalog; search_service; stock_and_requests | VP (fraco: catalog) |
| 25 | L3-G01 | gemini-2.5-flash | 1 | ledger | LedgerService; AnalyticsService; UnitRegistryService; ClaimService | VP |
| 26 | L3-G05 | gemini-3.1-pro-preview | 3 | ledger | Ledger; Registry; Analytics | VP |
| 27 | L2-D2 | gemini-3.1-pro-preview | 7 | inventory | InventoryCore; Search; Status | VP |
| 28 | L2-D2 | gemini-2.5-flash | 10 | catalog | StockManagement; ReagentCatalog; ReagentSearch; SearchViewBuilder; RequestStatusViewer | VP (fraco: catalog) |
| 29 | L3-G08 | gemini-2.5-flash | 5 | ledger | LedgerService; RegistryService; ClaimService; AnalyticsService; S1ReadService; S3ReadService | VP |
| 30 | L3-G08 | gemini-3.7-flash | 2 | ledger | Unit Registry Service; Claims Service; Movement & Ledger Service; Projection & Analytics Service | VP |
