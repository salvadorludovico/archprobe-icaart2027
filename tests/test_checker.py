"""Pontos de erro silencioso: cada invariante precisa FALHAR numa arquitetura construída para violá-lo."""
import copy, json
from pathlib import Path
from archprobe.domain import load_domain
from archprobe.checker import check_invariants, check_constraints, signature
from archprobe.baselines import monolith

ROOT = Path(__file__).resolve().parents[1]
D1 = load_domain(ROOT / "protocolo/dominios/L0-D1.json")
D4 = load_domain(ROOT / "protocolo/dominios/L0-D4.json")


def comp(cid, caps, owns, derived=None, replicas=1, coord=False):
    return {"id": cid, "name": cid, "capabilities": caps, "owns": owns, "derived": derived or [], "replicas": replicas, "replicas_coordinated": coord}


def test_monolith_satisfies_all_invariants():
    inv = check_invariants(monolith(D1), D1)
    assert all(inv.values()), inv


def test_split_conserved_state_without_coordination_violates_I1():
    a = {"components": [comp("C1", ["P1", "P2", "P6"], ["S1", "S2", "S3"]), comp("C2", ["P3", "P4", "P5"], ["S1", "S4"])], "edges": []}
    inv = check_invariants(a, D1)
    assert inv["I1"] is False
    a["edges"] = [{"from": "C1", "to": "C2", "kind": "coordination"}]
    assert check_invariants(a, D1)["I1"] is True


def test_replicated_writer_without_coordination_violates_conservation():
    a = {"components": [comp("C1", ["P1", "P2", "P3", "P4", "P5", "P6"], ["S1", "S2", "S3", "S4"], replicas=3)], "edges": []}
    assert check_invariants(a, D1)["I1"] is False
    a["components"][0]["replicas_coordinated"] = True
    assert check_invariants(a, D1)["I1"] is True


def test_derived_copy_without_update_edge_violates_derivability():
    a = {"components": [comp("C1", ["P1", "P2", "P4", "P6"], ["S1", "S2", "S3", "S4"]),
                        comp("C2", ["P3", "P5"], [], derived=[{"state": "S4", "from": "C1"}, {"state": "S1", "from": "C1"}])],
         "edges": [{"from": "C1", "to": "C2", "kind": "update"}]}
    assert check_invariants(a, D1)["I2"] is True
    a["edges"] = []
    assert check_invariants(a, D1)["I2"] is False


def test_writer_not_owner_without_call_violates():
    a = {"components": [comp("C1", ["P2", "P3", "P4", "P5", "P6"], ["S1", "S2", "S3", "S4"]), comp("C2", ["P1"], [])], "edges": []}
    inv = check_invariants(a, D1)
    assert inv["I1"] is False and inv["I3"] is False
    a["edges"] = [{"from": "C2", "to": "C1", "kind": "call"}]
    inv = check_invariants(a, D1)
    assert inv["I1"] is True and inv["I3"] is True


def test_uniqueness_two_owners_uncoordinated_violates():
    a = {"components": [comp("C1", ["P1", "P5"], ["S1", "S3", "S5"]), comp("C2", ["P2", "P3", "P4", "P6"], ["S1", "S2", "S4"])], "edges": []}
    assert check_invariants(a, D4)["I1"] is False


def test_constraints():
    a = {"components": [comp("C1", ["P1"], ["S1"])], "edges": []}
    con = check_constraints(a, D1)
    assert con["R-host"] is False and con["R-owner"] is False and con["R-durable"] is False and con["R-budget"] is True
    m = monolith(D1); con = check_constraints(m, D1)
    assert con["R-host"] and con["R-owner"] and con["R-staleness"] and con["R-budget"] and con["R-durable"] is False
    m["components"][0]["replicas"] = 2; m["components"][0]["replicas_coordinated"] = True
    assert check_constraints(m, D1)["R-durable"] is True


def test_staleness_none_reading_from_derived_copy_violates():
    a = {"components": [comp("C1", ["P2", "P3", "P4", "P5", "P6"], ["S1", "S2", "S3", "S4"]),
                        comp("C2", ["P1"], [], derived=[{"state": "S1", "from": "C1"}, {"state": "S3", "from": "C1"}])],
         "edges": [{"from": "C1", "to": "C2", "kind": "update"}]}
    assert check_constraints(a, D1)["R-staleness"] is False


def test_signature_partition_is_name_independent():
    a = {"components": [comp("X", ["P4", "P5", "P6"], ["S4"]), comp("Y", ["P1", "P2"], ["S1", "S2", "S3"]), comp("Z", ["P3"], [])], "edges": []}
    s = signature(a, D1)
    assert s["N"] == 3 and s["canonical_match"] is True


def test_monolito_satisfaz_invariantes_e_falha_durabilidade():
    """CLAIM-043: o mecanismo da saturação. Invariantes só são violados ao distribuir
    estado, então o monólito os satisfaz todos por construção; a durabilidade corre no
    sentido oposto e o monólito de uma réplica falha nela. Fixa a afirmação de dominância do monólito do artigo."""
    import copy
    from archprobe.run import instances
    from archprobe.baselines import monolith
    from archprobe.checker import check_invariants, check_constraints
    for i in instances(["L0"]):
        d = i["domain"]
        m = copy.deepcopy(monolith(d))
        for c in m["components"]:
            c["replicas"] = 1; c["derived"] = []
        assert all(check_invariants(m, d).values()), i["instance"]
        assert check_constraints(m, d)["R-durable"] is False, i["instance"]
