import json, glob, sys, collections
for tag in sys.argv[1:]:
    dosi = []; per_tipo = collections.Counter(); per_tipo_ok = collections.Counter(); motivi = collections.Counter()
    for f in glob.glob(f"../sim/{tag}/*.json"):
        try: d = json.load(open(f))
        except Exception: continue
        for r in d["dosi"]:
            dosi.append(r)
            for t in r["tipi"]: per_tipo[t] += 1
            if r["dose_giusta"]:
                for t in r["tipi"]: per_tipo_ok[t] += 1
            else:
                if r["rimaste_in_ruota"]: motivi["rimasta nella ruota"] += 1
                if r["cadute_fuori_vaschetta"] if "cadute_fuori_vaschetta" in r else 0: motivi["caduta fuori dalla vaschetta"] += 1
                if r["rimaste_in_vaschetta"]: motivi["rimasta nella vaschetta"] += 1
                if r["nel_bicchierino_sbagliate"]: motivi["pillola di un altro scomparto"] += 1
                if r["perse"]: motivi["persa"] += 1
    num = sum(1 for r in dosi if r.get("errore_numerico"))
    dosi = [r for r in dosi if not r.get("errore_numerico")]
    n = len(dosi); ok = sum(r["dose_giusta"] for r in dosi)
    sb = sum(1 for r in dosi if r.get("sblocchi"))
    print(f"{tag}: {ok}/{n} dosi giuste ({100*ok/max(n,1):.0f}%)  motivi: {dict(motivi)}  sblocchi usati: {sb}  scartate per errore numerico: {num}")
    print("   per tipo:", {t: f"{per_tipo_ok[t]}/{per_tipo[t]}" for t in per_tipo})
