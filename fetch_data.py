# Descarga datos de Red/Blue desde PokeAPI -> livingdex.html (solo se corre una vez)
import json, urllib.request, concurrent.futures as cf
API = "https://pokeapi.co/api/v2/"
def get(u):
    req = urllib.request.Request(u if u.startswith("http") else API + u, headers={"User-Agent": "livingdex-script"})
    return json.load(urllib.request.urlopen(req, timeout=30))

def one(i):
    sp = get(f"pokemon-species/{i}")
    enc = get(f"pokemon/{i}/encounters")
    e = {}
    for a in enc:
        for v in a["version_details"]:
            ver = v["version"]["name"]
            if ver in ("red", "blue"):
                for d in v["encounter_details"]:
                    k = (a["location_area"]["name"], d["method"]["name"])
                    e.setdefault(k, {"area": k[0], "method": k[1], "versions": set(), "min": 99, "max": 0, "chance": {}})
                    r = e[k]; r["versions"].add(ver); r["chance"][ver] = r["chance"].get(ver, 0) + d["chance"]; r["min"] = min(r["min"], d["min_level"]); r["max"] = max(r["max"], d["max_level"])
    return {"id": i, "name": next(n["name"] for n in sp["names"] if n["language"]["name"] == "en"),
            "from": int(sp["evolves_from_species"]["url"].rstrip("/").split("/")[-1]) if sp["evolves_from_species"] else None,
            "chain": sp["evolution_chain"]["url"],
            "enc": [dict(r, versions=sorted(r["versions"]), chance=max(r["chance"].values())) for r in e.values()]}

with cf.ThreadPoolExecutor(10) as ex:
    mons = list(ex.map(one, range(1, 152)))

# Cómo evoluciona cada uno (nivel / piedra / intercambio)
chains = {}
for u in {m["chain"] for m in mons}:
    def walk(n):
        for t in n["evolves_to"]:
            sid = int(t["species"]["url"].rstrip("/").split("/")[-1])
            d = t["evolution_details"][0] if t["evolution_details"] else {}
            chains[sid] = {"trigger": d.get("trigger", {}).get("name"), "level": d.get("min_level"),
                           "item": (d.get("item") or {}).get("name")}
            walk(t)
    walk(get(u)["chain"])
for m in mons:
    m["evo"] = chains.get(m["id"]); del m["chain"]
    if m["from"] and m["from"] > 151:  # pre-evoluciones de Gen 2+ (Pichu, Cleffa...) no existen en Red/Blue
        m["from"] = m["evo"] = None
# Los datos van dentro de livingdex.html (un solo archivo para computador y celular).
import re
html = open("livingdex.html", encoding="utf-8").read()
data = "const RAW1=" + json.dumps(mons, ensure_ascii=False, separators=(",", ":")) + ";"
html, n = re.subn(r'(<script id="raw1">).*?(</script>)', lambda m: m[1] + data + m[2], html, count=1, flags=re.S)
assert n == 1, "no encontré <script id=\"raw1\"> en livingdex.html"
open("livingdex.html", "w", encoding="utf-8").write(html)
print(len(mons), "ok")
