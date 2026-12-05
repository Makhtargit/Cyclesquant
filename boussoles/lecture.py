"""Lecture macro du trader et feux de régime (lecture, jamais une règle d'ordre).

Les feux reprennent exactement les définitions testées :
- feux actions (feux_calibres.md, version M) : inflation ≤ 3 % ; moyenne 200 en hausse sur 60 séances ;
  dollar large à plus de 0,5 % sous son plus haut d'un an ; indice en hausse sur 60 séances ;
- feux matières (feux_matieres.md) : taux réel 10 ans en baisse sur 63 séances ; moyenne 200 en hausse sur 60 séances ;
  dollar large à plus de 1 % sous son plus haut d'un an ; marché en hausse sur 20 séances.
Brideur : 3 ou 4 feux verts → 100 % de la position Boussole ; 2 → 50 % ; 0 ou 1 → 0 %.
Ces feux ne modifient pas les ordres du système : ils sont affichés à côté, comme taille conseillée."""
import numpy as np, pandas as pd

def inflation_connue(D, index):
    """Inflation sur un an (CPI), telle qu'elle était connue chaque jour : le chiffre du mois m paraît vers le 15 du mois m+1."""
    cpi = D.get("cpi", pd.Series(dtype=float)).dropna()
    if len(cpi) < 13: return pd.Series(np.nan, index=index)
    yoy = (cpi / cpi.shift(12) - 1) * 100
    dispo = pd.DatetimeIndex(yoy.index) + pd.offsets.MonthBegin(1) + pd.Timedelta(days=14)
    s = pd.Series(yoy.values, index=dispo).dropna()
    return s.reindex(s.index.union(index)).ffill().reindex(index)

def _serie(D, cle, index):
    x = D.get(cle, pd.Series(dtype=float)).dropna()
    return x.reindex(x.index.union(index)).ffill().reindex(index)

def feux(D, s, jeu="actions"):
    """Tableau jour par jour des 4 feux d'un marché (True = vert) et de leur nombre."""
    s = s.dropna(); ix = s.index
    usd = _serie(D, "usd_large", ix); pente = s.rolling(200).mean().diff(60)
    if jeu == "actions":
        inf = inflation_connue(D, ix)
        F = pd.DataFrame({"Inflation ≤ 3 %": inf <= 3, "Moyenne 200 qui monte": pente > 0,
                          "Dollar sous son plus haut": usd < usd.shift(1).rolling(252).max() * 0.995, "Hausse sur 60 séances": s.pct_change(60) > 0}, index=ix)
        ok = inf.notna() & pente.notna() & usd.shift(1).rolling(252).max().notna()
    else:
        rr = _serie(D, "dfii10", ix)
        F = pd.DataFrame({"Taux réel en baisse": rr.diff(63) < 0, "Moyenne 200 qui monte": pente > 0,
                          "Dollar sous son plus haut": usd < usd.shift(1).rolling(252).max() * 0.99, "Hausse sur 20 séances": s.pct_change(20) > 0}, index=ix)
        ok = rr.diff(63).notna() & pente.notna() & usd.shift(1).rolling(252).max().notna()
    F = F.astype(bool)
    F["n"] = F.sum(axis=1).where(ok)
    return F

def brideur(n):
    if n is None or n != n: return None
    return 1.0 if n >= 3 else (0.5 if n >= 2 else 0.0)

def details_feux(D, s, jeu="actions"):
    """Valeurs du jour derrière chaque feu, pour l'affichage."""
    s = s.dropna(); ix = s.index; usd = _serie(D, "usd_large", ix); m200 = s.rolling(200).mean()
    haut = usd.shift(1).rolling(252).max()
    out = {}
    if jeu == "actions":
        inf = inflation_connue(D, ix)
        out["Inflation ≤ 3 %"] = (f"{inf.iloc[-1]:.1f} %".replace(".", ","), "seuil 3 %")
        out["Hausse sur 60 séances"] = (f"{(s.iloc[-1] / s.iloc[-61] - 1) * 100:+.1f} %".replace(".", ","), "sur 60 séances")
        seuil_d = 0.995
    else:
        rr = _serie(D, "dfii10", ix)
        out["Taux réel en baisse"] = (f"{rr.iloc[-1] - rr.iloc[-64]:+.2f} pt".replace(".", ","), "sur 63 séances")
        out["Hausse sur 20 séances"] = (f"{(s.iloc[-1] / s.iloc[-21] - 1) * 100:+.1f} %".replace(".", ","), "sur 20 séances")
        seuil_d = 0.99
    out["Moyenne 200 qui monte"] = (f"{(m200.iloc[-1] / m200.iloc[-61] - 1) * 100:+.1f} %".replace(".", ","), "pente sur 60 séances")
    out["Dollar sous son plus haut"] = (f"{(usd.iloc[-1] / haut.iloc[-1] - 1) * 100:+.1f} %".replace(".", ","), f"seuil {(seuil_d - 1) * 100:.1f} % sous le plus haut d’un an".replace(".", ","))
    return out

def series_lecture(D, ndx, asof):
    """Séries de la lecture macro, jour par jour, jusqu'à la séance analysée."""
    nd = ndx.loc[:asof].dropna(); ix = nd.index; X = pd.DataFrame(index=ix)
    X["ndx"] = nd
    X["taux10"] = _serie(D, "dgs10", ix); X["reel"] = _serie(D, "dfii10", ix); X["fed"] = _serie(D, "fedfunds", ix)
    X["inflation"] = inflation_connue(D, ix)
    X["dollar"] = _serie(D, "usd_large", ix); X["dollar_haut6m"] = X.dollar.shift(1).rolling(126).max()
    X["vix"] = _serie(D, "vix", ix); X["vix_pic20"] = X.vix.rolling(20).max()
    X["brent"] = _serie(D, "brent", ix)
    # sensibilité : corrélation sur 60 séances entre les variations du taux 10 ans et les rendements du Nasdaq 100
    X["sensibilite"] = X.taux10.diff().rolling(60).corr(np.log(X.ndx).diff())
    return X

def decor(X, n_feux):
    """Lecture assistée de la grille de décision. Renvoie (étiquette, niveau, critères) ; c'est le trader qui tranche."""
    L = X.iloc[-1]
    dollar_franchi = bool(L.dollar >= 0.995 * L.dollar_haut6m) if L.dollar_haut6m == L.dollar_haut6m else False
    panique = bool(L.vix > 30)
    reflux = bool(L.vix_pic20 >= 30 and L.vix <= 0.85 * L.vix_pic20)
    taux_haut = bool(L.taux10 >= 4.5)
    inf_haute = bool(L.inflation > 2) if L.inflation == L.inflation else False
    entree_bloquee = bool(L.taux10 >= 4.8)
    crit = [("Panique · VIX au-dessus de 30", panique, f"VIX {L.vix:.1f}".replace(".", ",")),
            ("Dollar au-dessus du plus haut de ses derniers mini-cycles (6 mois)", dollar_franchi, f"{(L.dollar / L.dollar_haut6m - 1) * 100:+.1f} % du plus haut".replace(".", ",")),
            ("Taux hauts (≥ 4,5 %) avec une inflation au-dessus de 2 %", taux_haut and inf_haute, f"10 ans {L.taux10:.2f} % · inflation {L.inflation:.1f} %".replace(".", ",")),
            ("Pas d’entrée au-dessus de 4,8 % sur le 10 ans", entree_bloquee, f"10 ans {L.taux10:.2f} %".replace(".", ",")),
            ("Feux de régime contradictoires (2 sur 4)", n_feux == 2, f"{int(n_feux)}/4" if n_feux == n_feux else "—")]
    if panique: lab, niv = ("PANIQUE · ENTRER AU REFLUX" if reflux else "PANIQUE"), "bad"
    elif dollar_franchi or (taux_haut and inf_haute): lab, niv = "DÉGRADÉ", "bad"
    elif n_feux == n_feux and n_feux <= 1: lab, niv = "DÉGRADÉ", "bad"
    elif n_feux == 2 or entree_bloquee: lab, niv = "ILLISIBLE", "warn"
    else: lab, niv = "FAVORABLE", "ok"
    return lab, niv, crit
