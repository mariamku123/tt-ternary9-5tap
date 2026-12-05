# Side-by-side: 3-tap release (p9-rc1, Lab 15 numbers) vs this trial run.
import json, re, sys
d = sys.argv[1]; m = json.load(open(f"{d}/metrics.json")); log = open(f"{d}/trial.log").read()
taps = re.search(r"TAPS=(\d+)", log)[1]; dens = re.search(r"DENSITY_PCT=(\d+)", log)[1]
def tests(k):
    r = re.search(k + r".*?TESTS=(\d+) PASS=(\d+) FAIL=(\d+)", log)
    return (f"{r[2]}/{r[1]}", r[3] == "0") if r else ("missing", False)
g = lambda k, dflt=None: m.get(k, dflt)
ant = g("antenna__violating__nets", g("antenna__violating__nets__count"))
rows = [
 ("Taps / density target",   "3 / 45 %",  f"{taps} / {dens} %", None),
 ("Std cells (incl. tap)",   "-",         g("design__instance__count__stdcell"), None),
 ("Utilization (core)",      "29.1 %",    f"{100*g('design__instance__utilization'):.1f} %", None),
 ("Setup WS (all corners)",  "+15.23 ns", f"{g('timing__setup__ws'):+.2f} ns", g("timing__setup__ws") > 0),
 ("Hold WS (all corners)",   "+0.42 ns",  f"{g('timing__hold__ws'):+.2f} ns",  g("timing__hold__ws") > 0),
 ("Route DRC",               "0",         g("route__drc_errors"), g("route__drc_errors") == 0),
 ("Magic DRC",               "0",         g("magic__drc_error__count"), g("magic__drc_error__count") == 0),
 ("LVS errors",              "0",         g("design__lvs_error__count"), g("design__lvs_error__count") == 0),
 ("Antenna nets",            "0",         ant, ant in (0, None)),
 ("Max slew / cap",          "4 / 1",     f"{g('design__max_slew_violation__count')} / {g('design__max_cap_violation__count')}", None),
 ("Power (nom tt)",          "1.32 mW",   f"{1000*g('power__total'):.2f} mW", None),
]
for name, k in [("RTL main", "RTL main"), ("RTL bring-up", "RTL bringup"), ("GL main", "GL main"), ("GL bring-up", "GL bringup")]:
    v, ok = tests(k); rows.append((name, "10/10" if "main" in k else "2/2", v, ok))
print(f"{'Check':26s} {'3-tap release':>14s} {taps+'-tap trial':>14s}  result\n" + "-" * 66)
bad = 0
for n, a, b, ok in rows:
    bad += ok is False
    print(f"{n:26s} {str(a):>14s} {str(b):>14s}  {'PASS' if ok else ('FAIL' if ok is False else 'info')}")
print("-" * 66 + f"\nVERDICT: {'CLEAN (all checks pass)' if bad == 0 else f'{bad} check(s) FAIL'}")
