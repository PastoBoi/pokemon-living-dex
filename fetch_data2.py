# Descarga datos de Gold/Silver/Crystal desde PokeAPI -> livingdex.html (solo se corre una vez).
# Uso: python3 fetch_data2.py [carpeta-cache]   (la cache evita volver a descargar)
import json, os, sys, urllib.request, concurrent.futures as cf
API = "https://pokeapi.co/api/v2/"
CACHE = sys.argv[1] if len(sys.argv) > 1 else None
VERS = ("gold", "silver", "crystal")

def get(path):
    f = CACHE and os.path.join(CACHE, path.replace("/", "_") + ".json")
    if f and os.path.exists(f): return json.load(open(f))
    d = json.load(urllib.request.urlopen(urllib.request.Request(API + path, headers={"User-Agent": "livingdex-script"}), timeout=30))
    if f: json.dump(d, open(f, "w"))
    return d

def one(i):
    sp, enc = get(f"pokemon-species/{i}"), get(f"pokemon/{i}/encounters")
    e = {}
    for a in enc:
        for v in a["version_details"]:
            ver = v["version"]["name"]
            if ver not in VERS: continue
            for d in v["encounter_details"]:
                conds = [c["name"] for c in d["condition_values"]]
                m = sub = d["method"]["name"]
                if m.startswith("headbutt"): m = "headbutt"  # bajo/normal/alto depende del ID de entrenador
                swarm = "swarm-yes" in conds
                if swarm and m == "walk": m = "swarm"
                extra = {c.split("-", 1)[0]: c.split("-", 1)[1] for c in conds if c.startswith(("coins-", "trade-", "weekday-", "other-"))}
                time = next((c[5:] for c in conds if c.startswith("time-")), "any")
                k = (a["location_area"]["name"], m, swarm)
                r = e.setdefault(k, {"area": k[0], "method": m, **({"swarm": True} if swarm else {}), "versions": set(), "min": 99, "max": 0, "ch": {}, "times": set(), **extra})
                r["versions"].add(ver); r["times"].add(time)
                r["ch"][(ver, time, sub)] = r["ch"].get((ver, time, sub), 0) + d["chance"]
                r["min"] = min(r["min"], d["min_level"]); r["max"] = max(r["max"], d["max_level"])
    out = []
    for r in e.values():
        ch, times = r.pop("ch"), r.pop("times")
        # PokeAPI repite filas en algunos casos (ej. pesca de Silver sin hora: suma ×3); se ignoran sumas > 100.
        ok = [c for c in ch.values() if c <= 100]
        r["chance"] = max(ok) if ok else 100
        # Momentos del día en que tiene la mejor probabilidad (vacío = a cualquier hora).
        best = {t for (v, t, _), c in ch.items() if c == r["chance"]}
        r["time"] = [] if "any" in best or len(best) == 3 else sorted(best, key=["morning", "day", "night"].index)
        out.append(dict(r, versions=sorted(r["versions"], key=VERS.index)))
    return {"id": i, "name": next(n["name"] for n in sp["names"] if n["language"]["name"] == "en"),
            "from": int(sp["evolves_from_species"]["url"].rstrip("/").split("/")[-1]) if sp["evolves_from_species"] else None,
            "chain": sp["evolution_chain"]["url"].split("/v2/")[1].rstrip("/"), "enc": out}

with cf.ThreadPoolExecutor(10) as ex:
    mons = list(ex.map(one, range(1, 252)))

chains = {}
for u in {m["chain"] for m in mons}:
    def walk(n):
        for t in n["evolves_to"]:
            sid = int(t["species"]["url"].rstrip("/").split("/")[-1])
            ds = t["evolution_details"]
            d = next((x for x in ds if (x.get("version_group") or {}).get("name") in ("gold-silver", "crystal")), ds[0] if ds else {})
            stats = d.get("relative_physical_stats")
            chains[sid] = {k: v for k, v in {
                "trigger": (d.get("trigger") or {}).get("name"), "level": d.get("min_level"),
                "item": (d.get("item") or {}).get("name"), "held": (d.get("held_item") or {}).get("name"),
                "happy": d.get("min_happiness"), "time": d.get("time_of_day") or None,
                "stats": {1: "atk", -1: "def", 0: "eq"}.get(stats) if stats is not None else None}.items() if v}
            walk(t)
    walk(get(u)["chain"])

johto = {int(e["pokemon_species"]["url"].rstrip("/").split("/")[-1]): e["entry_number"]
         for e in get("pokedex/original-johto")["pokemon_entries"]}
for m in mons:
    m["evo"] = chains.get(m["id"]); m["johto"] = johto[m["id"]]; del m["chain"]
    if m["from"] and m["from"] > 251: m["from"] = m["evo"] = None
# Los datos van dentro de livingdex.html (un solo archivo para computador y celular).
import re
html = open("livingdex.html", encoding="utf-8").read()
data = "const RAW2=" + json.dumps(mons, ensure_ascii=False, separators=(",", ":")) + ";"
html, n = re.subn(r'(<script id="raw2">).*?(</script>)', lambda m: m[1] + data + m[2], html, count=1, flags=re.S)
assert n == 1, "no encontré <script id=\"raw2\"> en livingdex.html"
open("livingdex.html", "w", encoding="utf-8").write(html)
print(len(mons), "ok")
