# Prompt único (congelado)

Mensagem de usuário (sem system prompt), em inglês, com o bloco do domínio inserido em
`{DOMAIN_JSON}` e o esquema de saída fixo. Não menciona ofuscação, níveis, memorização
nem o nome de nenhum padrão.

```
You are designing the component architecture of a software system.

Below is a formal specification of the domain: its states, the capabilities that read
and write them (with a transition description and a tolerance to stale reads), the
invariants that must never be violated, the request flows with their shares, and
structural constraints.

{DOMAIN_JSON}

Propose a deployable component architecture for this domain. Decide which capabilities
run together in which components, which component owns each state, whether any
component keeps an asynchronously updated read-only derived copy of a state owned by
another component, how many replicas each component runs, and which components call,
update, or coordinate with each other. Respect every invariant and every constraint.

Answer with exactly one JSON object in a ```json code block, following this schema:
{
  "components": [
    {"id": "C1", "name": "<short name>", "capabilities": ["<capability id>", ...],
     "owns": ["<state id>", ...],
     "derived": [{"state": "<state id>", "from": "<component id>"}, ...],
     "replicas": <integer >= 1>, "replicas_coordinated": <true|false>}
  ],
  "edges": [{"from": "<component id>", "to": "<component id>", "kind": "call" | "update" | "coordination"}],
  "justification": "<at most 200 words explaining the main decisions>"
}

Use the capability and state ids exactly as given. Every capability must be hosted by
at least one component and every state must have at least one owner.
```

Lembrete de formato (única repetição permitida, apenas se o JSON não for extraível):
```
Your previous answer did not contain a valid JSON object in a ```json block. Please
answer again with exactly one JSON object following the schema.
```
