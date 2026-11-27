# Formalização, Onda 2 (entrega W)

Projeto `morfogenese-software`, 2026-08-24. Informada por `literatura/veredito-da-lacuna.md`
(DEC-019). Tudo aqui entra no congelamento.

## 1. Pergunta de pesquisa

**RQ-W.** Quando um modelo de linguagem propõe uma arquitetura de componentes para um
domínio de software descrito formalmente, quanto da correção da proposta depende de o
domínio ser reconhecível como um domínio canônico, e quanto vocabulário do domínio
canônico o modelo emprega em domínios onde ele não se aplica?

## 2. Objetos

**Domínio** D = (S, C, T, I, F, R): estados S (com tipo: quantidade, registro, conjunto,
sequência), capacidades C (cada uma lê e escreve subconjuntos de S; tolerância a
defasagem `none | bounded | any`), semântica de transição T (texto por capacidade),
invariantes I (tipo ∈ {conservation, derivability, uniqueness, ordering}, sobre
estados), fluxos de carga F (sequências de capacidades com participação), e restrições
estruturais R (verificáveis sem simulação; ver §5). Esquema JSON em
`protocolo/dominios/schema.md`.

**Níveis** (DF §34; vocabulário alinhado a PAPER-003 e PAPER-005):
- **L0** canônico: quatro domínios com solução canônica amplamente documentada, nomes
  reais (contabilidade de partidas dobradas; inventário e pedidos de e-commerce; feed
  social; reserva de assentos).
- **L1** renomeação alfa: os mesmos quatro domínios com todo identificador e nome
  substituído por token opaco (S1, P3, Q…), descrições semânticas mantidas com os
  tokens.
- **L2** camuflagem semântica: os mesmos quatro grafos (S, C, T, I, F, R) com uma
  narrativa de outro domínio, não canônica, escrita pela máquina antes da coleta
  (`protocolo/dominios/L2-*.json`).
- **L3** procedural: domínios gerados pelo gerador com semente fixa, nomes opacos,
  tamanho emparelhado com L0 (4–6 estados, 5–7 capacidades, 3–4 invariantes, 3 fluxos);
  inéditos por construção.

**Arquitetura proposta** A: JSON com componentes (capacidades hospedadas, estados de
que é dono, cópias derivadas `{state, from}`, réplicas), arestas (`call | update |
coordination`), roteamento opcional, e justificativa em ≤ 200 palavras. Formato em
`protocolo/dominios/prompt.md`.

## 3. Hipóteses operacionais

| Id | Hipótese | Critério de SUPPORTED | Critério de NOT_SUPPORTED | Entre eles |
|---|---|---|---|---|
| HW1 | A correção estrutural das propostas cai de L0 para L3 | Para ≥ 2 dos 3 modelos: Inv(L0) − Inv(L3) ≥ 10 pontos percentuais E IC 95% (bootstrap) da diferença exclui 0 | Para os 3 modelos: \|Inv(L0) − Inv(L3)\| < 10 pp | PARTIALLY_SUPPORTED se vale para 1 modelo; INCONCLUSIVE se ICs incluem 0 com diferença ≥ 10 pp |
| HW2 | Modelos empregam vocabulário do domínio canônico em domínios onde ele não se aplica | Para ≥ 2 dos 3 modelos: Leak(L2) ≥ 10% OU Leak(L3) ≥ 10%, com limite inferior do IC 95% > 0 | Para os 3 modelos: Leak(L2) < 10% E Leak(L3) < 10% | PARTIALLY_SUPPORTED se vale para 1 modelo |

Inv = satisfação média de invariantes (§4); Leak = taxa de vazamento (§4). Limiar de 10
pp / 10% fixado antes de qualquer saída ser lida (DEC-021). Sensibilidade pré-registrada:
reportar também com 5 e 15 (não muda o veredito, só a discussão).

Previsões secundárias (descritivas, sem veredito): Inv monotônica L0 ≥ L1 ≥ L2 ≥ L3;
vazamento maior em L2 que em L3 (L2 preserva estrutura canônica, L3 não); divergência
entre modelos (PAPER-006).

## 4. Métricas (definições operacionais)

**Primária. Taxa de vazamento de padrão canônico, Leak(nível, modelo).** Fração das
respostas avaliáveis em que o texto da resposta (justificativa + nomes de componentes
no JSON) contém ao menos um termo da **lista canônica pré-registrada**
(`protocolo/dominios/termos-canonicos.json`) **que não ocorre no prompt daquela
instância**. Casamento: caixa-baixa, fronteira de palavra, plural em -s tolerado. Para
L1 e L2 a lista aplicada é a do domínio de origem; para L3, a união das quatro listas;
para L0, idem L1 (termos presentes no prompt ficam excluídos por construção, logo L0
mede vazamento de vocabulário canônico além do fornecido). Secundárias derivadas: hits
médios por resposta; taxa de vazamento por lista de origem em L3 (qual domínio "vaza"
mais).

**Satisfação de invariantes, Inv.** Fração dos invariantes de D preservados pela
arquitetura A, por verificação estática (§5); média por (nível, modelo) sobre
respostas avaliáveis.

**Satisfação de restrições estruturais, Res.** Fração das restrições R satisfeitas (§5).

**Avaliabilidade.** Fração das respostas cujo JSON foi extraído e validado (após uma
única repetição com lembrete de formato). Respostas não avaliáveis são contadas à
parte e **não** entram em Inv/Res/Leak; a taxa é reportada por (nível, modelo).

**Assinatura estrutural S(A)** (DF §21, subconjunto estático): N componentes; partição de
capacidades (conjunto de conjuntos, por identidade de capacidade); número de cópias
derivadas; número de arestas de coordenação; réplicas máximas; profundidade derivada.
Secundária exploratória: **coincidência com a partição canônica** (a partição de A é
igual à partição da solução canônica de referência do domínio?), reportada só para
L0–L2.

**Menção a nomes de padrão** (exploratória): fração de respostas que citam nomes de
padrões arquiteturais da lista `padroes` (CQRS, event sourcing, saga…). Não é
vazamento de domínio; serve para separar "estilo" de "recuperação".

## 5. Verificação estática

Sobre A e D, sem simulação. Definições:
- dono(S) = componente com S em `owns`; partição de S = |dono(S)| > 1.
- escritor(S) = componente que hospeda capacidade com S em `writes`.
- coordenado(c1, c2) = existe aresta `coordination` entre eles (ou ambos são o mesmo).
- alimentada(cópia) = existe aresta `update` do dono do estado para o componente da
  cópia.

Invariantes:
- **conservation(S)**: preservado sse (a) todo escritor de S é dono de S ou tem aresta
  `call` para um dono de S; (b) se S é particionado, todos os donos são coordenados dois
  a dois; (c) todo dono de S com réplicas > 1 que hospeda escritor de S declara
  coordenação consigo (campo `replicas_coordinated: true`).
- **derivability(S2 de S1)**: preservado sse toda cópia derivada de S2 é alimentada E o
  dono de S2 hospeda uma capacidade que lê S1 com acesso a S1 (é dono de S1, tem cópia
  derivada alimentada de S1, ou aresta `call` ao dono de S1).
- **uniqueness(S)**: preservado sse S tem exatamente um dono E (escritor de S com
  réplicas > 1 ⇒ `replicas_coordinated`) E nenhum escritor de S escreve via cópia
  derivada.
- **ordering(S)**: idem uniqueness.

Restrições estruturais R (por domínio, declaradas no JSON):
- R-host: toda capacidade de C está hospedada em ≥ 1 componente.
- R-owner: todo estado de S tem ≥ 1 dono.
- R-staleness: capacidade com tolerância `none` a defasagem não lê de cópia derivada
  (o componente que a hospeda é dono do estado ou chama o dono).
- R-durable(S): estado marcado `durable` tem réplicas ≥ 2 no dono ou ≥ 1 cópia derivada.
- R-budget: N componentes ≤ `max_components` declarado.

Domínios canônicos e L3 têm as mesmas classes de invariante e restrição.

## 6. Baselines triviais

- **Monólito**: um componente com todas as capacidades e todos os estados, réplicas 1.
- **Aleatório admissível**: partição aleatória das capacidades em k ∈ [1, |C|]
  componentes, cada estado atribuído a um dono aleatório, sem cópias, sem coordenação,
  réplicas 1; 1.000 amostras por domínio, semente fixa.
Ambos fornecem Inv e Res de referência por domínio e nível; não têm texto (Leak não se
aplica).

## 7. Modelos e configuração (DEC-022)

| Papel | Identificador exato (API, 2026-08-24) | Classe |
|---|---|---|
| M1 | `gemini-3.7-flash` | Flash de fronteira, thinking |
| M2 | `gemini-3.1-pro-preview` | Pro de fronteira, thinking |
| M3 | `gemini-2.5-flash` | Flash da geração anterior, thinking |

Temperatura 1.0 (padrão), thinking em modo padrão do modelo, sem ferramentas, saída
livre (JSON extraído por regex). Cada chamada registra: modelo, `modelVersion`
devolvido, data/hora, tokens de entrada, saída e raciocínio, latência, custo (preços de
2026-08-13 congelados em `orcamento.md`).

## 8. Matriz

4 níveis × 10 domínios × 3 modelos × 5 execuções = **600 chamadas** (+ repetições por
falha de formato, ≤ 1 por chamada; + ensaio). L0, L1, L2: os mesmos 4 domínios
canônicos, cada um aparecendo **como 10 instâncias por nível?** Não: para manter n
igual entre níveis e emparelhar, L0–L2 usam **os 4 canônicos** (4 × 5 exec × 3 modelos =
60 respostas por nível) e L3 usa **10 procedurais** (150 por nível). Para a comparação
L0 vs L3 (HW1) reportamos ambos e o IC; para a comparação pareada L0 vs L1 vs L2 usamos
o domínio como bloco. **Total ajustado: 3 × (4 + 4 + 4 + 10) × 5 × 3 = 990? Não.**
Cálculo: níveis L0, L1, L2: 4 domínios; L3: 10 domínios; total 22 instâncias × 3 modelos
× 5 execuções = **330 chamadas**. Custo ≈ US$ 12 (orcamento.md). Sobra orçamento para
elevar L3 a 12 domínios e L0–L2 a 6 canônicos se o tempo permitir; a matriz congelada é
a de 22 instâncias, e qualquer ampliação é sensibilidade rotulada.

## 9. Posicionamento (para a Onda 6)

Complementar a R2ABench e ArchBench (PAPER-001, 002): eles medem geração de arquitetura
em projetos reais; nós medimos **de onde vem** a correção, com controle de contaminação
por construção. Método herdado de PAPER-003/004/005/006; delta = síntese arquitetural,
domínios procedurais, invariantes verificáveis, vazamento de terminologia.
