"""O erro silencioso do ensaio EXP-000: o modelo recebeu o cabeçalho do prompt.md em vez do prompt."""
import json
from pathlib import Path
from archprobe.llm import load_prompt_template, render_prompt
from archprobe.domain import load_domain, domain_for_prompt, normalize_architecture, validate_architecture

ROOT = Path(__file__).resolve().parents[1]


def test_prompt_template_is_the_english_block():
    main, retry = load_prompt_template()
    assert main.startswith("You are designing the component architecture")
    assert '"components"' in main and "{DOMAIN_JSON}" in main and "Mensagem" not in main
    assert retry.startswith("Your previous answer")


def test_rendered_prompt_contains_domain_and_no_reference_fields():
    d = load_domain(ROOT / "protocolo/dominios/L0-D1.json")
    p = render_prompt(domain_for_prompt(d))
    assert '"post_journal_entry"' in p and "canonical_partition" not in p and '"level"' not in p
    assert "{DOMAIN_JSON}" not in p and "obfusc" not in p.lower() and "memoriz" not in p.lower()


def test_normalize_aliases_and_names():
    d = load_domain(ROOT / "protocolo/dominios/L0-D1.json")
    a = {"components": [{"id": "C1", "states": ["account_balances", "S2", "S3", "S4"], "capabilities": ["post_journal_entry", "P2", "P3", "P4", "P5", "P6"], "replicas": "2"}],
         "connections": [{"source": "C1", "target": "C1", "type": "Call"}]}
    n = normalize_architecture(a, d)
    assert n["components"][0]["owns"] == ["S1", "S2", "S3", "S4"] and n["components"][0]["capabilities"][0] == "P1"
    assert n["components"][0]["replicas"] == 2 and n["edges"][0]["kind"] == "call"
    assert validate_architecture(n, d) == []
