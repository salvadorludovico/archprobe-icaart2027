# Ameaças à validade, versão congelada (reavaliar na Onda 5)

| Tipo | Ameaça | Mitigação no protocolo | Residual |
|---|---|---|---|
| Construto | Verificação estática não mede desempenho | Só invariantes e restrições estruturais; declarado como limitação 1 | Correção ≠ qualidade |
| Construto | Lista de termos: falsos positivos/negativos | Pré-registrada; termos genéricos excluídos; termos do prompt excluídos; amostra revisada (exploratório) | Paráfrases não capturadas |
| Construto | Vazamento pode ser estilo, não recuperação | Reportar com S(A) e coincidência com partição canônica | Interpretação |
| Interna | n = 4 domínios canônicos | Cluster bootstrap; ICs largos declarados | Poder baixo em L0–L2 |
| Interna | L3 mais fácil/difícil que L0 por tamanho | Emparelhamento de tamanho; Res/Inv das baselines por domínio como referência | Dificuldade semântica não emparelhável |
| Interna | Prompt único | Congelado; sensibilidade fora do orçamento | Efeito de prompt não estimado |
| Interna | Falha de parsing tratada como degradação | Contada à parte; avaliabilidade reportada | Viés se avaliabilidade cair muito em L3 |
| Externa | Uma família de modelos (Gemini) | Declarado; três gerações/classes | Generalidade |
| Externa | Domínios procedurais vs reais | Limitação 2 | — |
| Conclusão | 5 execuções, temperatura 1.0 | ICs; sem pooling | — |
| Conclusão | Precedentes de ofuscação; C2 modesta | Citar PAPER-003..006; reivindicar operacionalização | — |
