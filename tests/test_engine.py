"""Engine checks. Run: python tests/test_engine.py"""
import os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "engine"))
import bailey as B  # noqa: E402


def mats_sample():
    S = [s for s in B.SIEVES if s <= 25.0]
    def g(vals): return {str(s): v for s, v in zip(S, vals)}
    return {
        "CA1": dict(name="12.5 mm chip", grad=g([100, 100, 92, 55, 8, 3, 2.5, 2.2, 2, 1.8, 1.4]), gsb=2.705, abs=1.1, luw=1430, ruw=1580),
        "CA2": dict(name="9.5 mm chip", grad=g([100, 100, 100, 96, 22, 5, 3, 2.5, 2.2, 2, 1.7]), gsb=2.690, abs=1.3, luw=1410, ruw=1560),
        "CA3": {},
        "FA1": dict(name="Manufactured sand", grad=g([100, 100, 100, 100, 98, 78, 50, 32, 20, 13, 8.5]), gsb=2.650, abs=1.6, luw=1600, ruw=1750),
        "FA2": {}, "FA3": {},
        "F1": dict(name="Limestone MF", grad=g([100, 100, 100, 100, 100, 100, 100, 100, 99, 95, 80]), gsb=2.720, abs=0),
        "F2": dict(name="Hydrated lime", grad=g([100] * 10 + [95]), gsb=2.300, abs=0),
    }


def test_forward_totals_100():
    fw = B.forward_blend(mats_sample(), 118, {"CA1": 60, "CA2": 40}, {"FA1": 100}, 10.0, f2_pct=1.0, conv=1000, pcs=2.36)
    assert abs(sum(fw["pct"].values()) - 100) < 1e-9 and fw["pct"]["F2"] == 1.0
    print("forward blend:", fw["pct"])


def test_backcalc_roundtrip():
    m = mats_sample()
    rnd = random.Random(3)
    for _ in range(25):
        cuw = rnd.uniform(108, 127); a = rnd.uniform(20, 80)
        fw = B.forward_blend(m, cuw, {"CA1": a, "CA2": 100 - a}, {"FA1": 100}, rnd.uniform(8, 11), f2_pct=1.0, rounded=False, pcs=2.36)
        bc = B.back_calc(m, fw["pct"], 12.5, 1000.0)
        assert abs(bc["cuw_pct"] - cuw) < 1e-6, (bc["cuw_pct"], cuw)
        assert abs(bc["ca_vol"]["CA1"] - a) < 1e-6
        assert abs(bc["vol_fa"] - fw["vol_fa"]) < 1e-6
    print("back-calculation round trip ok")


def test_forward_equal_piles_total_100():
    m = mats_sample(); m["CA3"] = dict(m["CA2"]); m["FA2"] = dict(m["FA1"])
    for cuw in range(95, 121):
        for ca in ({"CA1": 20, "CA2": 40, "CA3": 40}, {"CA1": 50, "CA2": 50}, {"CA1": 34, "CA2": 33, "CA3": 33}):
            fw = B.forward_blend(m, cuw, ca, {"FA1": 50, "FA2": 50}, 6.0, f2_pct=1.5, conv=1000)
            assert abs(sum(fw["pct"].values()) - 100) < 1e-6, fw["pct"]
    print("equal piles total 100")


def test_dust_target():
    m = mats_sample()
    for t in (6, 8, 10):
        fw = B.forward_blend(m, 115, {"CA1": 60, "CA2": 40}, {"FA1": 100}, t, f2_pct=1.0, conv=1000)
        assert abs(B.blend_gradation(m, fw["pct"])[0.075] - t) <= 0.11, (t, fw)
    # lime alone passes the target: no Filler 1, and the blend says where it lands
    fw = B.forward_blend(m, 105, {"CA1": 60, "CA2": 40}, {"FA1": 100}, 3.0, f2_pct=2.0, conv=1000)
    assert fw["pct"]["F1"] == 0 and fw["dust"] > 3
    print("dust target met")


def test_pile_checks_allow_whole_number_rounding():
    m = mats_sample()
    assert not B.pile_checks(m["CA1"], "CA", 1000)
    g = dict(m["CA1"]["grad"]); g.update({"1.18": 3, "0.6": 2, "0.3": 2, "0.15": 2, "0.075": 2.4})
    assert not B.pile_checks(dict(m["CA1"], grad=g), "CA", 1000)          # 2 on the #100, 2.4 on the #200
    g["0.075"] = 3.4
    assert [c["key"] for c in B.pile_checks(dict(m["CA1"], grad=g), "CA", 1000)] == ["0.075"]
    g = dict(m["CA1"]["grad"]); g["4.75"] = 80
    assert [c["key"] for c in B.pile_checks(dict(m["CA1"], grad=g), "CA", 1000)] == ["4.75"]
    assert B.pile_checks(dict(m["CA1"], gsb=27.05), "CA", 1000)[0]["key"] == "gsb"
    assert B.pile_checks(dict(m["CA1"], luw=1580, ruw=1430), "CA", 1000)[0]["key"] == "luw"
    print("pile checks ok")


def test_lab_checks():
    mix = {"materials": mats_sample(), "settings": {"gb": 1.03}, "targets": {"vma": 17.0, "va": 3.5}, "trials": []}
    def go(**kw):
        res = {"pb": 6.2, "gmb": [2.390, 2.396], "gmm": [2.470, 2.474], **kw}
        return B.trial_results(mix, {"pct": {"CA1": 45, "CA2": 25, "FA1": 18, "F1": 11, "F2": 1}, "results": res}, 12.5)["volumetrics"]
    assert not go()["checks"]
    assert go(gmm=[2.37])["bad"] and go(gmb=[23.9])["bad"] and go(pb=62)["bad"]
    v = go(gmm=[2.470, 2.44]); assert v["checks"] and not v["bad"]
    print("lab checks ok")


def test_prediction_direction():
    ref = {"volumetrics": {"vma": 16.0, "va": 3.0, "pb": 6.0, "pba": 0.4}, "ratios": {"pct_pcs": 24.0, "CA": 0.40, "FAc": 0.70, "FAf": 0.75}, "abs": 1.0}
    new = {"ratios": {"pct_pcs": 22.0, "CA": 0.40, "FAc": 0.70, "FAf": 0.75}, "abs": 1.0, "gsb": 2.7, "gca": 2.7}
    p = B.predict({}, ref, new, None, {"va": 3.5})
    assert abs(p["dvma"] - 1.0) < 1e-6, p["dvma"]          # 2% less passing PCS opens 1% VMA
    print("prediction ok: dVMA", p["dvma"], "Pb", round(p["pb"], 2))


def test_suggest_runs_and_respects_limits():
    m = mats_sample()
    mix = {"materials": m, "settings": {"gb": 1.03}, "targets": {"vma": 17.0, "va": 3.5},
           "trials": [{"id": "T1", "pct": {"CA1": 45, "CA2": 25, "FA1": 18, "F1": 11, "F2": 1},
                       "results": {"pb": 6.2, "gmb": [2.390, 2.396], "gmm": [2.470, 2.474]}}]}
    an = B.analyze_mix(mix)
    s = B.suggest(mix, mix["trials"][0], mix["trials"][0]["pct"], {"F2": True}, an["nmas"])
    for o in s["options"]:
        assert abs(sum(o["pct"].values()) - 100) < 1e-6 and o["pct"]["F2"] == 1
        small = [k for k, v in o["pct"].items() if B.KIND[k] != "F" and 0.05 < v < 5 - 1e-9]
        print(o["title"], o["pct"], "VMA", o["prediction"]["vma"], "Pb", o["prediction"]["pb"], "small piles", small)


if __name__ == "__main__":
    test_forward_totals_100(); test_forward_equal_piles_total_100(); test_dust_target(); test_pile_checks_allow_whole_number_rounding(); test_lab_checks(); test_backcalc_roundtrip(); test_prediction_direction(); test_suggest_runs_and_respects_limits()
    print("all checks passed")
