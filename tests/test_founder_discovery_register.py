import json

import pytest

from quantai.paper.model import canonical
from quantai.research import founder_discovery_register as r


def case(n=1, segment="quant_research", level=0, generated=True):
    return {"case": f"C{n:04d}", "segment": segment, "workflow": r.SEGMENTS[segment],
            "steps": {k: "confirmed_declared" if i < level else "unknown" for i, k in enumerate(r.STEPS)},
            "gates": dict.fromkeys(r.GATES, "not_applicable_generated" if generated else "confirmed_declared")}


def raw(*rows, generated=True):
    return canonical({"schema": r.SCHEMA, "mode": "generated_hypothetical" if generated else
                      "authorized_pseudonymous_declarations", "cases": list(rows)})


def test_generated_hand_oracle():
    b = r.summary(raw(case(1), case(2, "financial_ml", 2), case(3, "financial_open_source", 5)))
    assert b["case_count"] == 3
    assert b["highest_stage_counts"] == dict(zip(("no_steps_confirmed", *r.STEPS), (1, 0, 1, 0, 0, 1), strict=True))
    assert b["actual_independently_verified_customers"] == 0
    assert b["actual_independently_verified_buyers"] == 0
    assert "C0003" not in r.render(b).decode()


def test_real_declarations_never_traction():
    b = r.summary(raw(case(generated=False, level=5), generated=False))
    assert b["case_count"] is None and b["highest_stage_counts"] is None
    assert b["actual_independently_verified_leads"] == 0


def test_large_unverified_group():
    b = r.summary(raw(*(case(i, generated=False, level=5) for i in range(1, 6)), generated=False))
    assert b["highest_stage_counts"][r.STEPS[-1]] == 5
    assert b["actual_independently_verified_customers"] == 0


def test_complement_suppressed():
    b = r.summary(raw(*(case(i, generated=False, level=5 if i == 1 else 1)
                         for i in range(1, 8)), generated=False))
    assert b["case_count"] == 7 and b["highest_stage_counts"] is None


@pytest.mark.parametrize("field,value", [("case", "person@email.example"), ("case", "C0000"),
                                        ("case", "../test"), ("case", 1000), ("segment", {}),
                                        ("segment", "invented"), ("workflow", "forecast"),
                                        ("steps", []), ("gates", {}), ("extra", "no")])
def test_bad_record(field, value):
    c = case()
    c[field] = value
    with pytest.raises(ValueError):
        r.parse(raw(c))


@pytest.mark.parametrize("gate", r.GATES)
@pytest.mark.parametrize("state", ["unknown", "refused_declared"])
def test_human_gates_fail_closed(gate, state):
    c = case(generated=False, level=3)
    c["gates"][gate] = state
    with pytest.raises(ValueError):
        r.parse(raw(c, generated=False))


@pytest.mark.parametrize("level", range(1, 5))
def test_skip_predecessor(level):
    c = case(level=5)
    c["steps"][r.STEPS[level-1]] = "unknown"
    with pytest.raises(ValueError):
        r.parse(raw(c))


def test_refusal_stops_later_stage():
    c = case(level=4)
    c["steps"][r.STEPS[1]] = "refused_declared"
    with pytest.raises(ValueError):
        r.parse(raw(c))


def test_no_mixed_generated_gate():
    c = case()
    c["gates"][r.GATES[0]] = "confirmed_declared"
    with pytest.raises(ValueError):
        r.parse(raw(c))


def test_no_mixed_observer_gate():
    c = case(generated=False)
    c["gates"][r.GATES[0]] = "not_applicable_generated"
    with pytest.raises(ValueError):
        r.parse(raw(c, generated=False))


def test_duplicate_cases():
    with pytest.raises(ValueError):
        r.parse(raw(case(), case()))


def test_count_bound():
    with pytest.raises(ValueError):
        r.parse(raw(*(case(i) for i in range(1, 66))))


@pytest.mark.parametrize("data", [b'{}', b'{"schema":1,"schema":1}', b'[]', b'x' * (r.MAX_BYTES + 1)])
def test_strict_bytes(data):
    with pytest.raises(ValueError):
        r.parse(data)


def test_empty_is_honest():
    b = r.summary(raw())
    assert b["case_count"] == 0 and sum(b["highest_stage_counts"].values()) == 0


def test_exact_roundtrip_tamper(tmp_path):
    source = tmp_path/"register.json"
    source.write_bytes(raw(case(level=2)))
    pin = r.paths._sha(source.read_bytes())
    a, b = tmp_path/"out-a", tmp_path/"out-b"
    first = r.create(a, source, pin)
    assert first == r.create(b, source, pin)
    assert r.verify(a, first["summary_sha256"], source, pin) == first
    assert json.loads((a/r.JSON).read_bytes())["case_count"] == 1
    with pytest.raises(ValueError):
        r.create(a, source, pin)
    with pytest.raises(ValueError):
        r.verify(a, "0"*64, source, pin)
    with pytest.raises(ValueError):
        r.verify(a, first["summary_sha256"], source, "0"*64)
    (a/r.HTML).write_bytes(b"tampered")
    with pytest.raises(ValueError):
        r.verify(a, first["summary_sha256"], source, pin)
    (b/"extra.txt").write_text("no")
    with pytest.raises(ValueError):
        r.verify(b, first["summary_sha256"], source, pin)


def test_create_wrong_pin_leaves_no_output(tmp_path):
    source = tmp_path/"register.json"
    source.write_bytes(raw(case()))
    out = tmp_path/"missing"
    with pytest.raises(ValueError):
        r.create(out, source, "0"*64)
    assert not out.exists()
