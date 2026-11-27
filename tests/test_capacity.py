import sys; sys.path.insert(0, "src")
from archprobe.domain import load_domain
from archprobe.capacity import capacity, monolith_reference
from archprobe.baselines import monolith

def test_monolith_one_replica_is_bottleneck_one_no_communication():
    d = load_domain("protocolo/dominios/L0-D1.json")
    r = monolith_reference(d, 1)
    assert abs(r["bottleneck"] - 1.0) < 1e-9 and r["communication"] == 0.0

def test_replicas_scale_reads_not_writes():
    d = load_domain("protocolo/dominios/L0-D1.json")
    r1, r3 = monolith_reference(d, 1), monolith_reference(d, 3)
    w = r1["write_share"]
    assert abs(r3["bottleneck"] - (w + (1 - w) / 3)) < 1e-6 and r3["bottleneck"] < r1["bottleneck"]

def test_remote_read_counts_on_owner_and_in_communication():
    d = load_domain("protocolo/dominios/L0-D1.json")
    m = monolith(d)
    # separa uma capacidade de leitura em um segundo componente sem cópia derivada: lê o dono por chamada
    reads = [c for c in d["capabilities"] if not c["writes"] and c["reads"]]
    p = reads[0]["id"]
    m["components"][0]["capabilities"] = [x for x in m["components"][0]["capabilities"] if x != p]
    m["components"].append({"id": "reader", "capabilities": [p], "owns": [], "derived": [], "replicas": 1})
    m["edges"] = [{"from": "reader", "to": m["components"][0]["id"], "kind": "call"}]
    r = capacity(m, d)
    assert r["communication"] > 0.0
    assert r["bottleneck"] <= 1.0 + 1e-9
