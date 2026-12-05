"""Décision d'ordre par part et niveaux qui déclencheraient un ordre à la prochaine clôture.
action() reprend mot pour mot l'arbre de décision des ordres de la v7.0 (app.py) : il est seulement sorti de l'affichage
pour que l'application et l'alerte du soir (fichiers/alerte_ordres.py) utilisent exactement la même règle."""
import numpy as np, pandas as pd
from .calcul import nb

EXE = ("ACHETER À LA CLÔTURE", "VENDRE À LA CLÔTURE", "REMPLACER À LA CLÔTURE", "TOUT VENDRE")
TECH = ("SOX", "Logiciel", "NDX")

def action(n, a, b, k2, dedans, dd):
    """a = lignes de la part à la clôture précédente, b = lignes du jour ; dd = capital / plus haut − 1 (None si inconnu)."""
    ta, tb = {t for t, _ in a}, {t for t, _ in b}; wa, wb = sum(w for _, w in a), sum(w for _, w in b)
    if dd is not None and dd <= -0.30: return "TOUT VENDRE", "bad"
    if b and not a: return "ACHETER À LA CLÔTURE", "ok"
    if a and not b: return "VENDRE À LA CLÔTURE", "bad"
    if a and b and ta != tb: return "REMPLACER À LA CLÔTURE", "warn"
    if a and b and abs(wb - wa) >= 0.005: return f"AJUSTER À {nb(wb * 100, 0)} %", "info"
    if a and b: return "TENIR", "ok"
    if k2 and n in TECH and dedans: return "INTERDIT D'ACHETER (K2)", "bad"
    return "RESTER EN CASH", "mute"

def est_ordre(o): return o in EXE or o.startswith("AJUSTER")

def niveaux_demain(E, O, PF, B, pos1, cap_hi=0.0, cap_now=0.0, vix=None):
    """Ce qui déclencherait un ordre (ou un blocage) à la prochaine clôture, avec la distance au cours du jour.
    Seuls les niveaux connus d'avance sont listés ; les signaux d'entrée S5 / S7 ne sont pas des niveaux de prix."""
    L = []
    def ajout(part, quoi, effet, niveau, cours, unite="", sens="sous", niv="bad"):
        d = (niveau / cours - 1) if (niveau and cours) else np.nan
        L.append(dict(part=part, quoi=quoi, effet=effet, niveau=niveau, cours=cours, unite=unite, sens=sens, distance=d, niv=niv))
    NOM = {"SOX": "Semi-conducteurs", "Logiciel": "Logiciel", "NDX": "Nasdaq 100"}
    for n in TECH:
        if n not in E: continue
        e = E[n]; A = e["A"]; held = bool(pos1.get(n))
        if held and A["investie"]:
            ajout(NOM[n], "Sortie du cycle (A)", "VENDRE la part", A["niveau_sortie"], e["prix"])
            if e["S5"]["valide"]:
                ajout(NOM[n], "Couteau S5", "fin du trade S5 : le cœur reste, le poids peut être ajusté", e["S5"]["invalidation"], e["prix"], niv="warn")
        elif not held:
            L.append(dict(part=NOM[n], quoi="Entrée", effet="ACHETER au prochain S5" + ("" if A["investie"] else " ou S7 (nouveau cycle)"), niveau=None, cours=e["prix"],
                          unite="", sens="", distance=np.nan, niv="ok"))
    if O is not None:
        if O.get("investie") and O.get("niveaux"):
            nv = O["niveaux"]
            if nv.get("stop_depart"): ajout("Or · mines + PHYS", "Stop de départ (GDX −10 %)", "VENDRE la part or", nv["stop_depart"], O["gdx"])
            ajout("Or · mines + PHYS", "Recul de l’or −13 %", "VENDRE la part or", nv["or_moins13"], O["or_prix"])
            ajout("Or · mines + PHYS", "Or −15 % avec taux réel ou dollar en hausse", "VENDRE la part or", nv["or_moins15"], O["or_prix"])
        elif not O.get("investie"):
            nd, na = sum(O["decor"].values()), sum(O["amorce"].values())
            L.append(dict(part="Or · mines + PHYS", quoi=f"Décor {nd}/3 · amorce {na}/3", effet="ACHETER le jour où les six conditions sont vertes", niveau=None, cours=None,
                          unite="", sens="", distance=np.nan, niv="ok" if nd == 3 else "mute"))
    ov = ((PF or {}).get("parts", {}).get("Or-VIX") or {}).get("ov")
    if ov:
        if ov.get("actif") and pos1.get("Or-VIX"):
            ajout("Or · rebond après panique", "GDX −25 % depuis l’achat", "VENDRE la part", ov["stop"], O["gdx"] if O else None)
            L.append(dict(part="Or · rebond après panique", quoi=f"126e séance (vers le {pd.Timestamp(ov['fin']).strftime('%d/%m')})", effet="VENDRE la part", niveau=None, cours=None,
                          unite="", sens="", distance=np.nan, niv="bad" if ov.get("reste", 99) <= 1 else "mute"))
        elif ov["pic"] >= 30 and not ov.get("or_investi"):
            ajout("Or · rebond après panique", "VIX sous 85 % de son pic", "ACHETER 2 mines", ov["seuil_reflux"], ov["vix"], niv="ok")
    if B:
        if B["actif"]:
            L.append(dict(part="K2 · tech", quoi=f'{B["semaines_au_dessus"]}/{B["semaines_requises"]} vendredis au-dessus', effet="levée du blocage (entrées tech de nouveau permises)",
                          niveau=B["m40"], cours=B["sp"], unite="", sens="au-dessus", distance=B["m40"] / B["sp"] - 1, niv="ok"))
        elif B["decor"]:
            ajout("K2 · tech", "S&P sous sa moyenne 40 semaines, clôture du vendredi", "BLOCAGE : plus d’entrée tech", B["m40"], B["sp"], niv="bad")
    if cap_hi > 0 and cap_now > 0:
        ajout("Break · capital", "Capital à −30 % du plus haut", "TOUT VENDRE", 0.70 * cap_hi, cap_now, unite=" $")
    return L
