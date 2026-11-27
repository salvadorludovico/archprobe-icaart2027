"""Vazamento de padrão canônico por lista pré-registrada (protocolo/formalizacao.md §4)."""
from __future__ import annotations
import json, re
from pathlib import Path


def load_terms(path: str | Path) -> dict[str, list[str]]:
    t = json.loads(Path(path).read_text())
    return {k: v for k, v in t.items() if not k.startswith("_")}


def _pat(term: str) -> re.Pattern:
    esc = re.escape(term.lower()).replace(r"\ ", r"[\s\-]+")
    return re.compile(r"(?<![a-z0-9])" + esc + r"(?:s|es)?(?![a-z0-9])", re.I)


_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def split_identifier(name: str) -> str:
    """'LedgerService' → 'Ledger Service'; 'order_service-v2' → 'order service v2'."""
    return _CAMEL.sub(" ", name).replace("_", " ").replace("-", " ")


def response_text(a: dict | None, raw: str) -> str:
    """Texto avaliado: justificativa + nomes de componentes (identificadores separados em palavras); senão o texto bruto."""
    if a is None: return raw
    parts = [str(a.get("justification", ""))] + [split_identifier(str(c.get("name", ""))) for c in a.get("components", [])]
    return "\n".join(parts)


def _base(term: str) -> str:
    """Forma base para colapsar variantes da lista (plural -s/-es, hífen/espaço)."""
    b = term.lower().replace("-", " ")
    for suf in ("es", "s"):
        if b.endswith(suf) and len(b) > len(suf) + 2 and not b.endswith("ss"):
            b = b[: -len(suf)]; break
    return b


def leak_hits(text: str, prompt: str, terms: list[str]) -> list[str]:
    """Termos da lista presentes no texto e ausentes do prompt; variantes colapsadas por forma base."""
    hits, seen = [], set()
    for t in terms:
        p = _pat(t)
        if p.search(text) and not p.search(prompt):
            b = _base(t)
            if b not in seen:
                seen.add(b); hits.append(t)
    return hits


def lists_for(level: str, source_domain: str, terms: dict) -> dict[str, list[str]]:
    dom = {k: v for k, v in terms.items() if k != "padroes"}
    if level in ("L0", "L1", "L2"):
        return {source_domain: dom[source_domain]}
    return dom  # L3: união, mantendo a origem
