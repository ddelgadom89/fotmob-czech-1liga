"""
Posición de cada jugador desde las plantillas de FotMob.
Lee los team_id de todos los data/*_latest.csv del repo y guarda:
  data/positions.csv  -> player_id, position (código FotMob), grupo (POR/DEF/MED/DEL)

Sirve igual para fotmob-czech-1liga y fotmob-top5. La app de Streamlit lo usa
para saber la posición de cada jugador.
"""
import glob
import os
import re
import time

import pandas as pd
from curl_cffi import requests

OUT = "data/positions.csv"
ROLES = {"keeper": "POR", "defender": "DEF", "midfielder": "MED", "attacker": "DEL"}

s = requests.Session(impersonate="chrome")


def primer_int(v):
    if isinstance(v, list):
        v = v[0] if v else None
    if isinstance(v, str):
        m = re.search(r"\d+", v)
        v = m.group() if m else None
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def grupo(code):
    if code is None or code < 10:
        return None
    fila = code // 10
    if fila == 1:
        return "POR"
    if fila in (2, 3, 4, 5):
        return "DEF"
    if fila in (6, 7, 8, 9):
        return "MED"
    return "DEL"


def plantilla(tid, pos, rol):
    def recorrer(o):
        if isinstance(o, dict):
            if "id" in o and ("positionIds" in o or "positionId" in o or "role" in o):
                pid = primer_int(o.get("id"))
                code = primer_int(o.get("positionIds") or o.get("positionId"))
                if pid and code:
                    pos.setdefault(pid, code)
                r = o.get("role")
                r = (r.get("key") if isinstance(r, dict) else r) or ""
                for k, g in ROLES.items():
                    if pid and k in str(r).lower():
                        rol.setdefault(pid, g)
            for v in o.values():
                recorrer(v)
        elif isinstance(o, list):
            for v in o:
                recorrer(v)

    for url in (f"https://www.fotmob.com/api/data/teams?id={tid}",
                f"https://www.fotmob.com/api/teams?id={tid}"):
        try:
            r = s.get(url, timeout=30)
            if r.status_code == 200:
                recorrer(r.json())
                return True
        except Exception as e:
            print(f"  {tid}: {e}")
    return False


def main():
    files = [f for f in glob.glob("data/*_latest.csv") if "teams" not in f]
    teams = set()
    for f in files:
        d = pd.read_csv(f, usecols=lambda c: c == "team_id")
        teams |= set(d["team_id"].dropna().astype(int))
    print(f"{len(teams)} equipos en {len(files)} archivos")

    pos, rol = {}, {}
    fallos = 0
    for i, tid in enumerate(sorted(teams), 1):
        ok = plantilla(tid, pos, rol)
        fallos += not ok
        if i % 10 == 0:
            print(f"  {i}/{len(teams)}")
        time.sleep(1)

    ids = sorted(set(pos) | set(rol))
    df = pd.DataFrame({"player_id": ids})
    df["position"] = df["player_id"].map(pos).astype("Int64")
    df["grupo"] = df["position"].map(lambda c: grupo(int(c)) if pd.notna(c) else None)
    df["grupo"] = df["grupo"].fillna(df["player_id"].map(rol))
    if df.empty:
        raise SystemExit("No se encontró ninguna posición: revisa la respuesta de FotMob.")
    os.makedirs("data", exist_ok=True)
    df.to_csv(OUT, index=False)
    print(f"Guardado {OUT}: {len(df)} jugadores ({df['position'].notna().sum()} con código), "
          f"{fallos} equipos sin respuesta")


if __name__ == "__main__":
    main()
