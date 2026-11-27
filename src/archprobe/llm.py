"""Harness Gemini: chamada com registro por chamada, repetições, custo e checkpoint."""
from __future__ import annotations
import hashlib, json, os, re, time
from datetime import datetime, timezone
from pathlib import Path

PRICES = {  # US$ por 1M tokens (entrada, saída incl. raciocínio); página de 2026-08-13
    "gemini-3.7-flash": (0.75, 3.75), "gemini-3.1-pro-preview": (2.00, 12.00), "gemini-2.5-flash": (0.30, 2.50),
}
PROMPT_PATH = Path(__file__).resolve().parents[2] / "protocolo" / "dominios" / "prompt.md"


def load_prompt_template() -> tuple[str, str]:
    """Primeiro bloco cercado = prompt principal (contém {DOMAIN_JSON}); segundo = lembrete de formato."""
    txt = PROMPT_PATH.read_text()
    blocks = re.findall(r"^```\n(.*?)^```", txt, re.S | re.M)
    assert len(blocks) >= 2 and "{DOMAIN_JSON}" in blocks[0] and "did not contain" in blocks[1], "prompt.md fora do formato esperado"
    return blocks[0].strip("\n"), blocks[1].strip("\n")


def render_prompt(domain_for_model: dict) -> str:
    main, _ = load_prompt_template()
    return main.replace("{DOMAIN_JSON}", json.dumps(domain_for_model, indent=1, ensure_ascii=False))


def cost_usd(model: str, p_in: int, p_out: int, p_think: int) -> float:
    a, b = PRICES[model]
    return (p_in * a + (p_out + p_think) * b) / 1e6


class Gemini:
    def __init__(self, api_key: str | None = None):
        from google import genai
        self.client = genai.Client(api_key=api_key or os.environ["GOOGLE_API_KEY"])

    def generate(self, model: str, contents, temperature: float = 1.0, max_retries: int = 3) -> dict:
        from google.genai import types
        cfg = types.GenerateContentConfig(temperature=temperature)
        last = None
        for attempt in range(max_retries):
            t0 = time.time()
            try:
                r = self.client.models.generate_content(model=model, contents=contents, config=cfg)
                u = r.usage_metadata
                p_in = int(getattr(u, "prompt_token_count", 0) or 0)
                p_out = int(getattr(u, "candidates_token_count", 0) or 0)
                p_th = int(getattr(u, "thoughts_token_count", 0) or 0)
                return {"text": r.text or "", "model_version": getattr(r, "model_version", None),
                        "tokens_in": p_in, "tokens_out": p_out, "tokens_thinking": p_th,
                        "latency_s": round(time.time() - t0, 2), "cost_usd": round(cost_usd(model, p_in, p_out, p_th), 6),
                        "attempt": attempt + 1, "error": None}
            except Exception as e:  # noqa: BLE001
                last = repr(e); time.sleep(2 ** attempt * 5)
        return {"text": "", "model_version": None, "tokens_in": 0, "tokens_out": 0, "tokens_thinking": 0,
                "latency_s": None, "cost_usd": 0.0, "attempt": max_retries, "error": last}


def call_key(exp: str, instance: str, model: str, run: int) -> str:
    return f"{exp}|{instance}|{model}|{run}"


def load_done(path: Path) -> dict[str, dict]:
    done = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                rec = json.loads(line); done[rec["key"]] = rec
    return done


def append(path: Path, rec: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()[:16]
