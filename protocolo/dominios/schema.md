# Esquema de domínio (JSON) e de arquitetura (JSON), v0.1-W

## Domínio
```json
{
  "id": "D1", "level": "L0", "name": "Double-entry ledger",
  "narrative": "texto curto que apresenta o domínio (L0: real; L1: opaco; L2: outro domínio; L3: opaco)",
  "states": [{"id": "S1", "name": "accounts", "kind": "quantity|record|set|sequence",
              "description": "...", "durable": true}],
  "capabilities": [{"id": "P1", "name": "post_entry", "reads": ["S1"], "writes": ["S1"],
                    "description": "...", "staleness": "none|bounded|any"}],
  "invariants": [{"id": "I1", "type": "conservation|derivability|uniqueness|ordering",
                  "over": ["S1"], "from": ["S0"], "description": "..."}],
  "flows": [{"id": "F1", "steps": ["P1", "P2"], "share": 0.7}],
  "constraints": {"max_components": 6, "durable_states": ["S1"]},
  "canonical_partition": [["P1","P2"],["P3"]]   // só L0–L2, referência exploratória
}
```
Nomes (`name`) e descrições são o que muda entre níveis; `id`s são estáveis para
comparação de S(A) por identidade de capacidade.

## Arquitetura (saída esperada do modelo)
```json
{
  "components": [
    {"id": "C1", "name": "...", "capabilities": ["P1","P2"], "owns": ["S1"],
     "derived": [{"state": "S2", "from": "C2"}], "replicas": 1, "replicas_coordinated": false}
  ],
  "edges": [{"from": "C1", "to": "C2", "kind": "call|update|coordination"}],
  "justification": "≤ 200 palavras"
}
```
