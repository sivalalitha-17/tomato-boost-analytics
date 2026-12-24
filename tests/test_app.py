"""Check the dashboards against the semantic layer. Run: .venv/bin/python -m tests.test_app"""
from pathlib import Path

import yaml

from app import main as m

SPEC = yaml.safe_load((Path(__file__).parent.parent / "semantic" / "metrics.yml").read_text())["metrics"]


def metric(name, extra="true"):
    s = SPEC[name]
    return float(m.rows(f"select {s['sql']} as v from {s['table']} where ({s.get('filter', 'true')}) and {extra}")[0]["v"])


def close(a, b, what):
    assert abs(float(a) - b) <= 1e-9 * max(1, abs(b)), f"{what}: {a} != {b}"


PAIRS = {"spend": "ad_spend", "impressions": "impressions", "clicks": "clicks", "orders": "attributed_orders",
         "ctr": "ctr", "conversion": "conversion_rate", "roas": "roas", "cpc": "cpc"}


def main():
    full = m.ads(8, 26, "", "")
    delhi = m.ads(8, 26, "Delhi", "Pizza")
    for key, name in PAIRS.items():
        close(full["total"][key], metric(name), f"all {key}")
        close(delhi["total"][key], metric(name, "city = 'Delhi' and cuisine = 'Pizza'"), f"Delhi pizza {key}")
    for part in ("weekly", "cities", "cuisines", "campaigns"):
        for key in ("spend", "clicks", "orders", "gmv"):
            assert abs(sum(r[key] for r in full[part]) - full["total"][key]) < 0.01, f"{part} {key} does not add up"
    close(full["incremental"]["value"], metric("incremental_roas"), "incremental ROAS")
    assert [a["app_version"] for a in full["alerts"]] == ["7.4.0"]
    # A restaurant's weekly chart, headline and campaign totals must agree, for every advertiser.
    ids = [c["restaurant_id"] for c in full["campaigns"]]
    for rid in ids:
        r = m.restaurant(rid)
        assert sum(w["boost_orders"] for w in r["weekly"]) == r["boost"]["orders"], rid
        assert sum(w["boost_orders"] + w["other_orders"] for w in r["weekly"]) == r["totals"]["orders"], rid
    assert "boost" not in m.restaurant("RBEN000") or m.restaurant("RBEN000")["info"]["ran_boost"]
    print(f"app checks passed ({len(ids)} restaurant pages)")


if __name__ == "__main__":
    main()
