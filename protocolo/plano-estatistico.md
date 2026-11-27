# Plano estatístico, Onda 2 (congelado)

Unidade de análise: uma resposta avaliável (modelo, nível, domínio, execução).
Estimandos: Inv, Res, Leak por (modelo, nível); diferenças Inv(L0) − Inv(L3) e
Leak(L2), Leak(L3) por modelo.

1. **Estimativas pontuais**: médias (Inv, Res) e proporções (Leak, avaliabilidade).
2. **Incerteza**: bootstrap percentil, 10.000 reamostragens, IC 95%. Para L0/L1/L2
   (mesmos 4 domínios), reamostrar por bloco de domínio (cluster bootstrap) para
   respeitar o emparelhamento; para L0 vs L3, bootstrap independente por nível com
   reamostragem por domínio.
3. **Vereditos**: exatamente os critérios de `formalizacao.md` §3, por modelo, depois
   agregados pela regra "≥ 2 de 3".
4. **Sem teste de hipótese paramétrico**: n de domínios é 4 (L0–L2) e 10 (L3); os ICs
   por bootstrap de cluster são reportados com essa ressalva. Sem pooling entre modelos
   como resultado primário.
5. **Análises pré-registradas secundárias**: tendência L0 ≥ L1 ≥ L2 ≥ L3 (descritiva,
   com ICs); Leak por lista de origem em L3; avaliabilidade por nível.
6. **Exploratório, rotulado**: coincidência com a partição canônica; menção a nomes de
   padrão; revisão manual de 30 respostas com vazamento para estimar falsos positivos da
   lista (reportar a taxa, não corrigir a métrica).
7. **Sensibilidade pré-registrada**: limiares 5 / 10 / 15 pp; exclusão do modelo M3;
   Leak com e sem nomes de componentes.
8. **Sementes**: geração de L3 com semente 20260824; bootstrap com semente 1; execuções
   do modelo não são determinísticas (temperatura 1.0), por isso 5 execuções.
9. **Tratamento de falhas**: chamada com erro de API é repetida até 3 vezes com espera;
   resposta sem JSON válido recebe uma repetição com lembrete; se persistir, conta como
   não avaliável. Nada é descartado sem registro.
