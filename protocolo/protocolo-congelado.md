# Protocolo congelado, v1, 2026-08-24 (entrega W)

Este arquivo é imutável após o commit `freeze: protocolo v1 2026-08-24`. Mudanças
posteriores só por `DESVIOS.md` com aprovação humana.

## Conteúdo congelado (por referência, no mesmo commit)
- `protocolo/formalizacao.md`: RQ-W, HW1, HW2 com critérios de veredito e limiar de
  10 pp / 10%; métricas (Leak primária; Inv, Res, avaliabilidade, S(A)); verificação
  estática; baselines; modelos e configuração; matriz de 22 instâncias × 3 modelos × 5.
- `protocolo/plano-estatistico.md`: bootstrap de cluster, 10.000, IC 95%; sem pooling;
  sensibilidades pré-registradas.
- `protocolo/variaveis.yaml`, `protocolo/matriz-de-experimentos.csv`,
  `protocolo/tabelas-vazias.md`, `protocolo/ameacas-a-validade.md`.
- `protocolo/dominios/`: esquema; prompt único e lembrete de formato; L0-D1..D4;
  L2-D1..D4; **listas de termos canônicos pré-registradas** (`termos-canonicos.json`),
  escritas antes de qualquer chamada de modelo; regra de geração de L1 (renomeação alfa
  mecânica: `S_k`, `P_k`, `I_k`, nomes → tokens `X<n>`, descrições reescritas por
  substituição dos nomes pelos tokens); parâmetros do gerador L3 (semente 20260824;
  4–6 estados, 5–7 capacidades, 3–4 invariantes de tipos distintos, 3–5 fluxos, 1–2
  estados deriváveis, 1 conservado, `max_components` = |C|; nomes opacos).
- `experiments/registry/MORFOGENESE_SOFTWARE-EXP-000..005.yaml`.

## Confronto com o regime da track (`veiculo/regime-experimental.md`, n = 10)
| Item | Track (faixa) | Este protocolo | Situação |
|---|---|---|---|
| Ambientes/benchmarks | 1–3 | 1 benchmark, 4 níveis, 14 domínios | no padrão |
| Baselines | 2–3 | 2 triviais + condição de referência L0 | no padrão |
| Repetições por condição | 3–10 (quem declara em ambiente estocástico usa 10) | 5 | no padrão; 10 ficaria em ≈ US$ 24, decisão diferida à Onda 3 pelo custo real |
| Ablações | 0–2 (spotlights ≥ 1) | 3 sensibilidades pré-registradas | acima |
| Dispersão | 1/10 reporta | IC 95% por bootstrap em tudo | acima |
| Teste estatístico | 0/10 | ICs; sem teste paramétrico | acima da convenção |
| Páginas | 4 estritas | 4 | igual |

## Parâmetros livres (DF §36), valores congelados
| Parâmetro | Valor |
|---|---|
| Limiar de HW1 | 10 pp (sensibilidade 5, 15) |
| Limiar de HW2 | 10% (sensibilidade 5, 15) |
| Execuções por instância | 5 |
| Temperatura | 1.0 |
| Repetição por falha de formato | 1 |
| Repetições por erro de API | 3, com espera exponencial |
| Semente L3 / aleatório / bootstrap | 20260824 / 20260824 / 1 |
| Bootstrap | 10.000 reamostragens, percentil, cluster por domínio |
| Modelos | gemini-3.7-flash; gemini-3.1-pro-preview; gemini-2.5-flash |
| Preços (US$/1M, 2026-08-13) | 0,75/3,75; 2,00/12,00; 0,30/2,50 |
| Teto da Onda 4 | US$ 40 |

## O que a Onda 5 pode e não pode fazer
Pode: computar exatamente o que está aqui, na ordem: avaliabilidade → Inv, Res, Leak
por (nível, modelo) → ICs → vereditos → sensibilidades → exploratório rotulado.
Não pode: mudar listas de termos, limiares, prompt, modelos ou domínios; promover
métrica secundária; excluir respostas sem registro.
