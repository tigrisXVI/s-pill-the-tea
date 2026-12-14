"""Riassunto prudente: ogni dose sbagliata conta, anche se la pillola e' sparita per un probabile errore numerico."""
import json, glob, sys, collections
res = {}
for tag in sys.argv[1:]:
    dosi = []
    for f in glob.glob(f"../sim/{tag}/*.json"):
        try: d = json.load(open(f))
        except Exception: continue
        dosi += d["dosi"]
    n = len(dosi); ok = sum(r["dose_giusta"] for r in dosi)
    mot = collections.Counter()
    for r in dosi:
        if r["dose_giusta"]: continue
        if r.get("rimaste_in_ruota"): mot["incastrata nella ruota"] += 1
        elif r.get("rimaste_in_vaschetta"): mot["rimasta nella vaschetta"] += 1
        elif r.get("nel_bicchierino_sbagliate"): mot["pillola di un altro scomparto"] += 1
        else: mot["rimbalzata o rotolata fuori"] += 1
    res[tag] = dict(giuste=ok, dosi=n, perc=round(100 * ok / max(n, 1), 1), motivi=dict(mot))
    print(f"{tag:18s} {ok:3d}/{n:3d}  {100*ok/max(n,1):5.1f}%  {dict(mot)}")
json.dump(res, open("../sim/riassunto_pillole.json", "w"), indent=1, ensure_ascii=False)
