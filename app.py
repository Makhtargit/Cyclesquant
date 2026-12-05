"""CyclesQuant (Boussoles SCANOPTIMUS9) — tableau de bord qui se met à jour seul.   Lancer :  streamlit run app.py
v7.4 (05/12/2026) : refonte, encadré « Demain », alerte du soir ; nouveau départ du modèle le 07/12/2026 (or-VIX antérieur écarté) ; cœur de 2 titres. Les calculs, seuils, règles et ordres sont ceux de la v7.0."""
import datetime as dt, re
from pathlib import Path
import numpy as np, pandas as pd, streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from boussoles.regles import MARCHES, SEUIL, SP
from boussoles.donnees import tout_charger
from boussoles.calcul import tout_calculer, historique, nb, pc, cone, rang, etat_break, or_vix, k2_mensuel, equiv_or
from boussoles import FICHIERS
from boussoles.modele import DEPLOIEMENT, lire_journal, completer, valoriser, ligne_journal, JOURNAL, cours_valorisation, VERSION
import json as _json
import json
from boussoles.titres import titres as calc_titres, THEMES, peremptions, or_titres, recalibrages, portefeuille, fige_or_vix, phase_temps_reel
from boussoles.ui import CSS, COUL, FOND, INK, SERIE, badge, chip, bar, jauge, jauge_lin, sparkline, carte, section, kv, table, point, feux_html
from boussoles import lecture as LEC
from boussoles import ordres as ORDRE

st.set_page_config(page_title="CyclesQuant", page_icon=":material/radar:", layout="wide", initial_sidebar_state="auto")   # « auto » : barre latérale repliée sur téléphone
def md(h): st.markdown(h.replace("\n", ""), unsafe_allow_html=True)
md(CSS)
def jour(d, court=False): return "—" if d is None or pd.isna(d) else pd.Timestamp(d).strftime("%d/%m" if court else "%d/%m/%Y")
COURT = {"SOX": "Semi-conducteurs", "Logiciel": "Logiciel", "NDX": "Nasdaq 100", "S&P 500": "S&P 500", "Mines d'or (GDX)": "Mines d'or", "Pétrolières (XLE)": "Pétrolières", "Or": "Or & mines"}
GDXN = "Mines d'or (GDX)"
SYMB = {"ok": "●", "warn": "▲", "bad": "■", "info": "◆", "mute": "○"}
APP_VERSION = "7.4"
CFG = dict(displayModeBar=False, scrollZoom=False)

LAYOUT = dict(hovermode="x unified", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#8a93a5", family="Inter, sans-serif", size=11), dragmode=False,
              legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, bgcolor="rgba(0,0,0,0)", font=dict(size=11, color="#8a93a5")),
              hoverlabel=dict(bgcolor="#111a2a", bordercolor="#232d40", font=dict(color="#eef1f6", family="JetBrains Mono, monospace", size=11)))
def axes(fig):
    fig.update_xaxes(showgrid=False, linecolor="#1a2232", tickcolor="#1a2232", ticks="outside", ticklen=3, showspikes=True, spikemode="across", spikethickness=1, spikecolor="#3a4558", spikedash="dot")
    fig.update_yaxes(gridcolor="#141c2a", zeroline=False, linecolor="#1a2232", side="right", ticks="", tickfont=dict(family="JetBrains Mono, monospace", size=10.5))
    return fig

# ---------------------------------------------------------------- données
@st.cache_data(ttl=6 * 3600, show_spinner="Téléchargement des cours, des taux, du dollar et des positions des spéculateurs…")
def charger():
    D, src = tout_charger(MARCHES); return D, src, dt.datetime.now()

@st.cache_data(show_spinner="Calcul des boussoles…", max_entries=12)
def calculer(_D, asof, memoire, cle):
    R = tout_calculer(_D, asof, memoire); H = historique(R[2], R[1]); return R + (H,)

with st.sidebar:
    md('<div class="cq-logo" style="font-size:13px;margin:4px 0 2px">CYCLES<b>QUANT</b></div>')
    st.caption(f"Version {APP_VERSION} · système sans X5, cœur de 2 titres (05/12/2026) · nouveau départ du modèle le 07/12/2026")
    if st.button("Mettre à jour les données", width="stretch"): charger.clear(); calculer.clear()
D, SRC, quand = charger()
if D["vix"].empty or D[SP].empty:
    st.error("Aucune donnée disponible (ni réseau, ni copie locale)."); st.stop()
seances = D["vix"].index[D["vix"].index <= min(D["vix"].index[-1], D[SP].index[-1])]
dernier = seances[-1]
with st.sidebar:
    md('<div class="lab" style="margin:14px 0 4px">Analyse</div>')
    asof = st.date_input("Séance analysée", value=dernier.date(), min_value=dt.date(1995, 1, 3), max_value=dernier.date())
    comparer = st.toggle("Comparer avec une autre séance", value=False)
    ref_def = seances[seances <= pd.Timestamp(asof)][-6] if (seances <= pd.Timestamp(asof)).sum() > 6 else seances[0]
    asof2 = st.date_input("Séance de comparaison", value=ref_def.date(), min_value=dt.date(1995, 1, 3), max_value=dernier.date(), disabled=not comparer)
    mem_lab = st.radio("Mémoire des statistiques", ["4 dernières années", "Tout l'historique (1990)"], index=0,
                       help="Âges, profondeurs, situations comparables et carte des prix. Les lois du VIX restent ajustées sur 1990-2026 (il faut assez de corrections).")
    memoire = 4 if mem_lab.startswith("4") else None
    md('<div class="lab" style="margin:18px 0 4px">Mon capital · break à −30 %</div>')
    _cf = Path(FICHIERS) / "capital.json"
    try: _sec = dict(st.secrets.get("capital", {}))          # en ligne : valeurs gardées dans les réglages secrets
    except Exception: _sec = {}
    try: _cap = json.loads(_cf.read_text())
    except Exception: _cap = {}
    _cap = {"plus_haut": float(_cap.get("plus_haut", _sec.get("plus_haut", 0)) or 0), "actuel": float(_cap.get("actuel", _sec.get("actuel", 0)) or 0)}
    cap_hi = st.number_input("Plus haut atteint ($)", min_value=0.0, value=_cap["plus_haut"], step=500.0)
    cap_now = st.number_input("Valeur aujourd'hui ($)", min_value=0.0, value=_cap["actuel"], step=500.0)
    if cap_now > cap_hi: cap_hi = cap_now
    if (cap_hi, cap_now) != (_cap["plus_haut"], _cap["actuel"]) and cap_now > 0:
        try: _cf.write_text(json.dumps({"plus_haut": cap_hi, "actuel": cap_now, "date": dt.date.today().isoformat()}))
        except Exception: pass
    st.caption("En ligne, la valeur par défaut vient des réglages secrets (section [capital]) ; une saisie ne dure que la visite."
               if _sec else "Reste sur ton ordinateur (fichiers/capital.json).")
    PER = peremptions()
    with st.expander("Péremption des listes et réglages"):
        for lab, ech, j in PER:
            n_ = "bad" if j < 0 else ("warn" if j <= 30 else "ok")
            md(f'<div class="small" style="margin:3px 0">{point(n_)}{lab} · {"expiré depuis " + str(-j) + " j" if j < 0 else "jusqu’au " + ech.strftime("%d/%m/%Y")}</div>')
        st.caption("Mise à jour : `python fichiers/mettre_a_jour.py` (notice : fichiers/NOTICE.md)")
    with st.expander("Sources des données"):
        st.caption(f"Données du {quand:%d/%m/%Y %H:%M}")
        for k, v in SRC.items():
            n_ = "ok" if v not in ("indisponible", "copie locale") else ("warn" if v == "copie locale" else "bad")
            md(f'<div class="small" style="margin:2px 0">{point(n_)}{k} · {v}</div>')
cle = str(quand)
asof, C, E, O, ST, LO, V, H = calculer(D, pd.Timestamp(asof), memoire, cle)
R2 = calculer(D, pd.Timestamp(asof2), memoire, cle) if comparer else None
if R2: _, C2, E2, O2, ST2, LO2, V2, _ = R2[:8]; d2 = jour(R2[0], True)

@st.cache_data(show_spinner="Sélection des titres…", max_entries=12)
def titres_du_jour(_E, _C, _T, asof_, cle_):
    try: return calc_titres(_E, _C, _T, asof_)
    except Exception as ex: return {"erreur": str(ex)}
TI = titres_du_jour(E, C, D.get("titres"), asof, cle)

def position_regle(n, E_, TI_=None):
    """Badge d'un marché = état de la règle (familles A et B), jamais une alerte (revue_app, 18/11/2026)."""
    e = E_[n]
    if not e["reglage"]["timable"]: return "NON TIMABLE", "info", "Pétrole : aucune règle ne bat la détention (petrole_2022). Stratégie A en repère."
    if n == "Mines d'or (GDX)":
        if O and O.get("investie"): return "OR INVESTI", "ok", "Stratégie or investie : cœur de 2 mines + PHYS. Ordres dans l’onglet Décisions et l'onglet Marchés · Or & mines."
        nd_, na_ = (sum(O["decor"].values()), sum(O["amorce"].values())) if O else (0, 0)
        return f"OR EN ATTENTE {nd_}/3 · {na_}/3", "mute", "Stratégie or (décor puis amorce) : achat à la clôture du jour où les six conditions sont vertes. Le cycle et le S5 de GDX ne servent que de lecture."
    t = (TI_ or {}).get(n) or {}
    if t.get("dispo"):
        niv = {"CŒUR": "ok"}.get(t["etat"], "mute"); return t["etat"], niv, t["texte"]
    if not e["A"]["investie"]: return "CYCLE FERMÉ", "bad", "Cycle terminé : on attend un signal S7."
    if e["S5"]["valide"]: return "S5 EN COURS", "ok", f"Cycle ouvert et trade S5 en cours (couteau sous {nb(e['S5']['invalidation'])})."
    return "CYCLE OUVERT", "info", "Cycle ouvert, pas de trade S5 en cours."
V = {n: position_regle(n, E, TI) for n in E}
if R2: V2 = {n: position_regle(n, E2) for n in E2}
ok_src = sum(v not in ("indisponible", "copie locale") for v in SRC.values())
mem_txt = "4 dernières années" if memoire else "1990-2026"
REC = recalibrages(E)
with st.sidebar:
    for lab, d_ in REC: md(f'<div class="small">{point("bad")}{lab}</div>')
    if not REC: md(f'<div class="small" style="margin-top:8px">{point("ok")}Recalibrage par sortie de cycle · aucun requis</div>')
_exp = [lab for lab, _, j in PER if j < 0] + [lab for lab, _ in REC]

def delta(txt): return f'<div class="small" style="margin-top:6px;color:#9fb6f7">⇄ {txt}</div>' if R2 else ""
def dnum(a, b, d=1, unite=""):
    x = a - b; return f'{"+" if x >= 0 else ""}{nb(x, d)}{unite}'
def fk(k): return "—" if k is None else ("1" if k == 1 else ("0,5" if k == 0.5 else "0"))
def sgn(x, d=1, u=" %"): return "—" if x is None or x != x else f'{"+" if x >= 0 else ""}{nb(x, d)}{u}'

# ---------------------------------------------------------------- matières premières (v5.8)
PERIODES = {"6 mois": 126, "1 an": 252, "3 ans": 756, "10 ans": 2520}
def graphique_mp(nom, mp, secteur, nom_secteur, nj):
    """Matière première associée : cours, moyennes 50 et 200, plus haut et plus bas d'un an ; en bas, le secteur rapporté à la matière première."""
    x = mp.loc[:asof].dropna(); x = x.iloc[-(nj + 200):]; m50, m200 = x.rolling(50).mean(), x.rolling(200).mean(); x, m50, m200 = x.iloc[-nj:], m50.iloc[-nj:], m200.iloc[-nj:]
    sec = secteur.loc[:asof].reindex(x.index).ffill(); ratio = (sec / x) / (sec / x).dropna().iloc[0] * 100
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.72, 0.28], vertical_spacing=0.06,
                        subplot_titles=(f"{nom} · cours, moyennes 50 et 200", f"{nom_secteur} rapporté à {nom.lower()} (base 100)"))
    fig.add_trace(go.Scatter(x=x.index, y=x.values, name=nom, line=dict(color=SERIE["or_"], width=1.8), hovertemplate="%{y:,.2f}<extra>" + nom + "</extra>"), 1, 1)
    fig.add_trace(go.Scatter(x=m50.index, y=m50.values, name="Moyenne 50", line=dict(color=SERIE["m50"], width=1.2)), 1, 1)
    fig.add_trace(go.Scatter(x=m200.index, y=m200.values, name="Moyenne 200", line=dict(color=SERIE["m200"], width=1.2)), 1, 1)
    h1, l1 = mp.loc[:asof].iloc[-252:].max(), mp.loc[:asof].iloc[-252:].min()
    for y, lab, col in [(h1, "plus haut 1 an", COUL["ok"]), (l1, "plus bas 1 an", COUL["bad"])]:
        fig.add_shape(type="line", x0=x.index[0], x1=x.index[-1], y0=y, y1=y, line=dict(color=col, width=1, dash="dot"), row=1, col=1)
        fig.add_annotation(x=x.index[0], y=y, text=f"{lab} · {nb(y, 1)}", showarrow=False, xanchor="left", yanchor="bottom", font=dict(color=col, size=10.5), row=1, col=1)
    fig.add_trace(go.Scatter(x=ratio.index, y=ratio.values, name=f"{nom_secteur} / {nom.lower()}", line=dict(color=SERIE["ndx"], width=1.4)), 2, 1)
    fig.add_shape(type="line", x0=ratio.index[0], x1=ratio.index[-1], y0=100, y1=100, line=dict(color="#3a4558", width=1, dash="dot"), row=2, col=1)
    fig.update_layout(height=520, margin=dict(l=4, r=4, t=46, b=8), **LAYOUT); axes(fig)
    for a in fig.layout.annotations[:2]: a.font = dict(size=11.5, color="#8a93a5"); a.x = 0; a.xanchor = "left"
    return fig

def bloc_mp(nom, cle, secteur_nom, titre=None):
    mp = D.get(cle, pd.Series(dtype=float)).dropna()
    if mp.empty or secteur_nom not in D: st.info(f"Cours de {nom.lower()} indisponible."); return
    x = mp.loc[:asof]; p_ = x.iloc[-1]; c20 = p_ / x.iloc[-21] - 1; h = x.iloc[-252:].max(); m200 = x.iloc[-200:].mean()
    md(section(titre or "Matière première · " + nom))
    cells = [(f"{nom} · dernier cours", nb(p_, 1), "info"), ("20 séances", pc(c20), "ok" if c20 >= 0 else "bad"),
             ("Sous le plus haut d’un an", pc(p_ / h - 1), "warn" if p_ / h - 1 < -0.1 else "ok"), ("Moyenne 200", ("au-dessus" if p_ > m200 else "en dessous") + f" · {pc(p_ / m200 - 1)}", "ok" if p_ > m200 else "bad")]
    md(strip(cells))
    nj = PERIODES[st.segmented_control("Période", list(PERIODES), default="1 an", key=f"mp_{cle}_{secteur_nom}", label_visibility="collapsed") or "1 an"]
    st.plotly_chart(graphique_mp(nom, mp, D[secteur_nom], COURT.get(secteur_nom, secteur_nom), nj), width="stretch", config=CFG)

def strip(cells, cols=None):
    """Bandeau de chiffres : [(libellé, valeur, niveau, détail?)]."""
    h = ""
    for c in cells:
        lab, val, niv = c[0], c[1], c[2]; det = c[3] if len(c) > 3 else ""
        col = COUL[niv] if niv in ("ok", "warn", "bad") else INK["hi"]
        nombre = bool(re.match(r"^[\s+\-−≈\d.,%/ ]+[\s\w%$€σ]{0,4}$", str(val))) or str(val)[:1] in "+-−0123456789"
        h += f'<div><div class="cq-k">{lab}</div><div class="cq-v{" num" if nombre else " txtv"}" style="color:{col}">{val}</div>' + (f'<div class="cq-d">{det}</div>' if det else "") + "</div>"
    return f'<div class="cq-strip" style="grid-template-columns:repeat({cols or len(cells)},minmax(0,1fr))">{h}</div>'

def inst_13f():
    """Alerte institutions (13f.md) : dernière déclaration 13F disponible, 23 gérants actifs."""
    try:
        f = pd.read_csv(Path(__file__).parent / "fichiers" / "institutions_13f.csv", parse_dates=["periode", "dispo"])
        r = f[f.dispo <= asof].iloc[-1]; on = bool(r.T4) or r.actif <= -0.02
        return ("Institutions · 13F", f"{'+' if r.actif >= 0 else ''}{r.actif * 100:.1f} pt", "warn" if on else "ok",
                f"part tech active, T{(r.periode.month - 1) // 3 + 1} {r.periode.year} · {r.reduisent:.0%} allègent" + (" · vendent dans la hausse" if r.T4 else ""))
    except Exception: return ("Institutions · 13F", "—", "mute", "fichier indisponible")

def defensives_en_tete(jusqua, fenetre=21):
    """Alerte de tension « défensives en tête » (defensives_signal, 22/11/2026) : la tech est encore haute (NDX à moins de 5 % de son plus haut
    de 126 séances) et XLP bat le S&P d'au moins 5 pts sur 21 séances. Allumée si le signal est apparu dans les `fenetre` dernières séances.
    Lecture, pas règle : 14 cas depuis 1999, baisse du NDX d'au moins 10 % dans les 3 mois une fois sur deux (contre 15 % en temps normal)."""
    try:
        x = D["titres"]["close"]["XLP"].loc[:jusqua].dropna(); s_ = D[SP].loc[:jusqua].dropna(); n_ = D["NDX"].loc[:jusqua].dropna()
        ix_ = x.index.intersection(s_.index).intersection(n_.index); x, s_, n_ = x[ix_], s_[ix_], n_[ix_]
        rel = x / x.shift(21) - s_ / s_.shift(21); sig = (n_ >= 0.95 * n_.rolling(126).max()) & (rel >= 0.05)
        r = sig.iloc[-fenetre:]
        if r.any(): d_ = r[r].index[-1]; return True, d_, float(rel[d_])
        return False, None, float(rel.iloc[-1])
    except Exception: return False, None, float("nan")

def alertes_decor(PF):
    """Famille C (tension de fin de cycle) et famille D (climat de creux), état du jour — familles_indicateurs."""
    f12 = C["fed_12m"] if C["fed_12m"] == C["fed_12m"] else 0.0; arme = C["taux10_6m"] >= SEUIL["taux10_6m"] or f12 >= 1.0
    i13 = inst_13f(); co = C.get("concentration", np.nan)
    fam_c = [("Coût du capital armé", arme), ("Taux réel", C["taux_reel_12m"] >= SEUIL["taux_reel_12m"]),
             ("Crédit sur marge", bool(C.get("marge_actif"))), ("Institutions 13F", i13[2] == "warn"), ("Concentration NDX", bool(C.get("concentration_60"))),
             ("Dispersion tech", bool(PF and PF["dispersion"])), ("Défensives en tête", defensives_en_tete(asof)[0])]
    fam_d = [("Correction généralisée", bool(PF and PF["n_corr"] == 3 and not PF["interrupteur"])), ("Peur · VIX", C["vix"] >= C["vix_q80"])]
    return fam_c, fam_d

ETATC = {"porteur": ("cycle porteur", "ok"), "couteau_s5": ("couteau · S5", "warn"), "couteau": ("correction", "mute")}

def revue_calc():
    """Revue du vendredi (alertes_frequence, k2_frequence, 20/11/2026) : K2 hebdomadaire et alertes lus à la clôture du vendredi.
    Les alertes de creux (famille D) ont une valeur mesurée ; celles de tension (famille C) sont du contexte, sans pouvoir d'annonce."""
    sp = D[SP].loc[:asof].dropna()
    if len(sp) < 260: return None
    fr = sp.groupby(pd.Grouper(freq="W-FRI")).tail(1).index; v_ = fr[-1]
    if (v_ + pd.offsets.BDay(1)).to_period("W-FRI") == v_.to_period("W-FRI") and len(fr) > 1: v_ = fr[-2]     # semaine en cours pas encore close
    B = etat_break(D, v_); Bm = k2_mensuel(D, asof)
    vx = D["vix"].loc[:v_].dropna(); q80 = vx.iloc[-250:].quantile(0.8)
    ph = {n: phase_temps_reel(E[n]["s"].loc[:v_], E[n]["seuil_mini"]).iloc[-1] for n in ["SOX", "Logiciel", "NDX"] if n in E}
    t10 = D["dgs10"].loc[:v_].dropna(); rr = D["dfii10"].loc[:v_].dropna(); ff = D.get("fedfunds", pd.Series(dtype=float)).loc[:v_].dropna()
    arme = (t10.iloc[-1] - t10.iloc[-127] >= SEUIL["taux10_6m"]) or (len(ff) > 13 and ff.iloc[-1] - ff.iloc[-13] >= 1.0)
    nd = E["NDX"]["s"].loc[:v_] if "NDX" in E else None; sous50 = nd is not None and nd.iloc[-1] < nd.iloc[-50:].mean()
    disp = []
    for n in ["SOX", "Logiciel", "NDX"]:
        if n not in E: continue
        s_ = E[n]["s"].loc[:v_]; h21 = s_.iloc[-21:].max(); disp.append((s_.iloc[-1] <= h21 * (1 - E[n]["seuil_mini"]), s_.iloc[-1] >= h21))
    i13 = inst_13f()
    fam_d = [("Correction généralisée", sum(1 - x for x in ph.values()) == 3 and not (arme and sous50), "rebond du NDX +4 à +5 pts sur 3 mois en moyenne"),
             ("Peur · VIX", vx.iloc[-1] >= q80, f"VIX {nb(vx.iloc[-1], 1)} contre 80e centile {nb(q80, 1)} · rebond +2 à +4 pts sur 3 mois")]
    fam_c = [("Coût du capital armé", arme), ("Taux réel", rr.iloc[-1] - rr.iloc[-253] >= SEUIL["taux_reel_12m"]),
             ("Crédit sur marge", bool(C.get("marge_actif"))), ("Institutions 13F", i13[2] == "warn"), ("Concentration NDX", bool(C.get("concentration_60"))),
             ("Dispersion tech", any(a for a, _ in disp) and any(b for _, b in disp))]
    dft = defensives_en_tete(v_); fam_c.append(("Défensives en tête", dft[0]))
    return dict(v=v_, B=B, Bm=Bm, fam_d=fam_d, fam_c=fam_c, dft=dft)

def etat_risque():
    """Break (break.md, décision du trader du 19/11/2026) : il l'emporte sur toutes les règles."""
    B = etat_break(D, asof)
    dd = (cap_now / cap_hi - 1) if cap_hi > 0 and cap_now > 0 else None
    coupe = dd is not None and dd <= -0.30; arret = dd is not None and dd <= -0.35
    return dict(B=B, dd=dd, coupe=coupe, arret=arret)

@st.cache_data(show_spinner="Portefeuille modèle…", max_entries=4)
def journal_modele(_D, jusqua, cle_):
    j, n = completer(_D, lire_journal(), jusqua=jusqua, max_seances=40)
    if n:
        try: j.to_csv(JOURNAL, index=False)          # sur ton ordinateur, le journal s'allonge ; en ligne, c'est GitHub Actions qui l'écrit
        except Exception: pass
    return j

@st.cache_data(show_spinner="Ordres du jour…", max_entries=8)
def positions_du(_D, asof_, prec_, cle_):
    a_, pos, B, _v = ligne_journal(_D, asof_, None if prec_ is None else {"positions": prec_}); return str(pd.Timestamp(a_).date()), pos, bool(B.get("actif"))

def regime_petrole():
    """Repère d'accélération (petrole_acceleration, 18/11/2026) : Brent V20 et écart à la moyenne 200 tous deux ≥ leur centile 70 sur 3 ans
    = régime de cycle probable (précision ×1,7 sur 1990-2008 et 2009-2026, 83-100 % des cycles reconnus avant mi-parcours). Lecture, pas un signal."""
    b = D.get("brent", pd.Series(dtype=float)).loc[:asof].dropna(); x = D["Pétrolières (XLE)"].loc[:asof].dropna()
    if len(b) < 1000: return None
    def f(s):
        r = np.log(s).diff(); v20 = np.log(s / s.shift(20)) / (r.rolling(20).std() * np.sqrt(20)); m200 = np.log(s / s.rolling(200).mean()) / (r.rolling(250).std() * np.sqrt(252))
        return v20, m200
    bv, bm = f(b); xv, _ = f(x); rk = lambda z: z.rolling(756, min_periods=500).rank(pct=True).iloc[-1]
    return dict(bv=bv.iloc[-1], bm=bm.iloc[-1], cbv=rk(bv), cbm=rk(bm), xv=xv.iloc[-1], cxv=rk(xv), on=bool(rk(bv) >= 0.7 and rk(bm) >= 0.7))

NOMP = {"SOX": "Semi-conducteurs", "Logiciel": "Logiciel", "NDX": "Nasdaq 100", "Or": "Or · mines + PHYS", "Or-VIX": "Or · rebond après panique"}
EXE = ORDRE.EXE

def ordres_calc(PF):
    """Ordres à l'impératif : ce que la règle impose à la clôture de la séance analysée (logique inchangée depuis la v7.0)."""
    idx = seances[seances < pd.Timestamp(asof)]
    if not len(idx) or not PF: return None
    _, pos0, _ = positions_du(D, idx[-1], None, cle)
    _, pos1, k2 = positions_du(D, pd.Timestamp(asof), _json.dumps(pos0), cle)
    dd = (cap_now / cap_hi - 1) if cap_hi > 0 and cap_now > 0 else None
    cap = cap_now if cap_now > 0 else None
    tc_ = (D.get("titres") or {}).get("close", pd.DataFrame())
    def prix(t):
        try: x = tc_[t].loc[:pd.Timestamp(asof)].dropna(); return float(x.iloc[-1]) if len(x) else None
        except Exception: return None
    def fmt(L):
        """Actions entières seulement : on arrondit à l'action inférieure, le reste reste en cash."""
        out = []
        for t, w in L:
            pr = prix(t)
            if cap and pr:
                q = int(w * cap // pr)
                out.append(f"<b>{t}</b> {q} action{'s' if q > 1 else ''} ({q * pr:,.0f} $)".replace(",", " ") if q > 0
                           else f"<b>{t}</b> 0 action (1 action = {pr:,.0f} $, au-dessus des {w * cap:,.0f} $ prévus)".replace(",", " "))
            else: out.append(f"<b>{t}</b> {nb(w * 100, 1)} %")
        return " · ".join(out)
    cartes = []
    for n in ["SOX", "Logiciel", "NDX", "Or", "Or-VIX"]:
        p_ = PF["parts"].get(n)
        if p_ is None: continue
        a, b = pos0.get(n, []), pos1.get(n, [])
        ta, tb = {t for t, _ in a}, {t for t, _ in b}; wa, wb = sum(w for _, w in a), sum(w for _, w in b)
        o, niv = ORDRE.action(n, a, b, k2, p_.get("dedans"), dd)          # arbre de décision de la v7.0, partagé avec l'alerte du soir
        if o == "TOUT VENDRE": det = "Break : capital à −30 % de son plus haut."
        elif o == "ACHETER À LA CLÔTURE": det = fmt(b)
        elif o == "VENDRE À LA CLÔTURE": det = fmt(a)
        elif o == "REMPLACER À LA CLÔTURE": det = "vendre " + ", ".join(sorted(ta - tb)) + " · acheter " + fmt([x for x in b if x[0] not in ta])
        elif o.startswith("AJUSTER") or o == "TENIR": det = fmt(b)
        elif o == "INTERDIT D'ACHETER (K2)": det = "Le signal est là, mais le blocage K2 interdit toute entrée tech nouvelle."
        else:
            if n == "Or-VIX":
                ov = p_["ov"]
                det = (f"VIX {nb(ov['vix'], 1)} · plus haut 20 s. {nb(ov['pic'], 1)}. Acheter à la clôture du jour où le VIX, après avoir atteint 30, repasse sous 85 % de son pic"
                       f" ({nb(ov['seuil_reflux'], 1) if ov['pic'] >= 30 else '≈ 25,5 pour un pic à 30'}) : {' · '.join(p_.get('tient_si', [])).replace('%)', ' %)')}, {nb(p_['poids'] * 100, 0)} % du capital."
                       + (" La part or est investie : pas d'achat." if ov.get("or_investi") else "") + " Sortie 6 mois après ou si GDX perd 25 %.")
            elif n == "Or":
                nd, na = sum(O["decor"].values()), sum(O["amorce"].values())
                det = f"Décor {nd}/3, amorce {na}/3. Acheter à la clôture du jour où les six conditions sont vertes : {' · '.join(p_.get('tient_si', [])).replace('%)', ' %)') or 'cœur de 2 mines + PHYS'}, {nb(p_['poids'] * 100, 0)} % du capital."
            else:
                e = E[n]; det = ("Acheter à la clôture du prochain S5." if e["A"]["investie"] else "Acheter à la clôture du prochain S7 (nouveau cycle) ou S5.") + f" Poids prévu {nb(p_['poids'] * 100, 0)} %."
        extra = ""
        if n == "Or-VIX" and p_["ov"].get("actif") and b:
            ov = p_["ov"]; extra += f'<div style="margin-top:6px">Acheté le {jour(ov["entree"])} (GDX {nb(ov["prix"])}, {pc(ov["perf"])}). Vendre à la clôture de la 126e séance (vers le {jour(ov["fin"])}, reste {ov["reste"]}), ou dès que GDX clôture sous {nb(ov["stop"])} (−25 %).</div>'
        if n not in ("Or", "Or-VIX"):                  # lecture « cycle fragile » (pres_sortie, cycle_fragile : information, pas une règle)
            try:
                e = E[n]; A = e["A"]
                if A["investie"]:
                    th_ = e["seuil_cycle"]; hiA = A["niveau_sortie"] / (1 - th_); s_ = e["s"]
                    dh = s_[s_ >= hiA * 0.9999].index
                    if len(dh):
                        bas = s_.loc[dh[-1]:]; dmin = bas.min() / A["niveau_sortie"] - 1
                        if dmin < 0.10: extra += f'<div style="margin-top:6px;color:{COUL["warn"]}">Cycle fragile : passé à {pc(dmin)} de sa sortie le {jour(bas.idxmin())}. Le poids est déjà réduit (fin de cycle proche × 0,5).</div>'
            except Exception: pass
        cartes.append(dict(n=n, nom=NOMP[n], ordre=o, niv=niv, det=det, extra=extra, exe=ORDRE.est_ordre(o)))
    return dict(cartes=cartes, pos0=pos0, pos1=pos1, k2=k2)

def poche_petrole(PF):
    R_ = regime_petrole(); dispo = max(0.0, min(0.25, PF["part_cash"]))
    mt = f" ({dispo * cap_now:,.0f} $)".replace(",", " ") if cap_now > 0 else ""
    acc_on = bool(R_ and R_["on"]); acc_c = COUL["ok"] if acc_on else INK["txt"]
    acc_d = f" (vitesse 20 s. centile {R_['cbv']:.0%}, écart à la moyenne 200 centile {R_['cbm']:.0%})" if R_ else ""
    return acc_on, (f'Accélération du Brent : <b style="color:{acc_c}">{"ALLUMÉE" if acc_on else "éteinte"}</b>{acc_d}. '
                    f'Seulement si un catalyseur d’offre durable est là (guerre, blocus, coupure qui dure) <b>et</b> que l’accélération est allumée : jusqu’à <b>{nb(dispo * 100, 0)} %</b>{mt} du capital, pris sur le cash, en XOM · CVX · COP. '
                    f'Stops : COP −8 %, XOM −5,4 %, CVX −5,8 %. Sortie : vitesse du Brent repassée sous zéro, ou XLE −15 % depuis son plus haut. Compte dans le capital du break. Note chaque trade dans ton journal.')

def modele_calc():
    """Portefeuille modèle du système depuis le déploiement (valeurs du journal, inchangées)."""
    j = journal_modele(D, pd.Timestamp(asof), cle)
    tc = cours_valorisation(D)
    if pd.Timestamp(asof) < DEPLOIEMENT or len(j) == 0: return dict(ok=False, j=j, tc=tc)
    v = valoriser(j, tc).loc[:pd.Timestamp(asof)]
    jj = j[pd.to_datetime(j.date) <= pd.Timestamp(asof)]
    if len(v) == 0 or len(jj) == 0: return dict(ok=False, j=j, tc=tc)
    last = {k: L for k, L in json.loads(jj.iloc[-1].positions).items()}
    perf = v.iloc[-1] / 100 - 1; pire = (v / v.cummax() - 1).min()
    def bench(serie):
        x = serie.loc[DEPLOIEMENT:pd.Timestamp(asof)].dropna(); return x.iloc[-1] / x.iloc[0] - 1 if len(x) > 1 else 0.0
    sp, ndx = bench(D[SP]), bench(D["NDX"]) if "NDX" in D else 0.0
    inv = sum(w for L in last.values() for _, w in L)
    return dict(ok=True, j=jj, tc=tc, v=v, last=last, perf=perf, pire=pire, sp=sp, ndx=ndx, inv=inv)

def series_macro():
    """Séries des indicateurs macro, jour par jour, avec les mêmes définitions que l'outil."""
    nd = D["NDX"].loc[:asof].dropna(); ix = nd.index; X = pd.DataFrame(index=ix); X["ndx"] = nd; X["ma50"] = nd.rolling(50).mean()
    t10 = D["dgs10"].reindex(ix).ffill(); X["taux10_6m"] = t10 - t10.shift(126)
    ff = D.get("fedfunds", pd.Series(dtype=float)).dropna(); X["fed_12m"] = (ff - ff.shift(12)).reindex(ix, method="ffill") if len(ff) else np.nan
    rr = D["dfii10"].reindex(ix).ffill(); X["taux_reel_12m"] = rr - rr.shift(252)
    usd = D["usd_large"].reindex(ix).ffill(); X["dollar_10s"] = usd / usd.shift(10) - 1
    X["vix"] = D["vix"].reindex(ix).ffill(); X["q80"] = X.vix.rolling(250, min_periods=120).quantile(0.8)
    arme = (X.taux10_6m >= SEUIL["taux10_6m"]) | (X.fed_12m >= 1.0); X["interrupteur"] = arme & (X.ndx < X.ma50); X["arme"] = arme
    mg = D.get("marge", pd.Series(dtype=float)).dropna()
    if len(mg) > 20:
        yoy = mg.pct_change(12); rec = yoy.rolling(6).max() - yoy; dispo = mg.index + pd.offsets.MonthBegin(1) + pd.Timedelta(days=24)
        X["marge_yoy"] = pd.Series(yoy.values, index=dispo).reindex(ix.union(dispo)).ffill().reindex(ix)
        X["marge_recul"] = pd.Series(rec.values, index=dispo).reindex(ix.union(dispo)).ffill().reindex(ix)
        X["alerte_marge"] = (X.marge_recul >= 0.20) & (X.ndx >= X.ndx.rolling(250, min_periods=200).max() * 0.95)
    ew = D.get("ndx_ew", pd.Series(dtype=float)).dropna()
    if len(ew) > 130:
        e6 = (nd / nd.shift(126) - 1) - (ew.reindex(ix).ffill() / ew.reindex(ix).ffill().shift(126) - 1); X["concentration"] = e6
    return X

def zones(fig, masque, couleur, row=None):
    m = masque.fillna(False).astype(bool); d = m.astype(int).diff().fillna(m.astype(int).iloc[0])
    debuts, fins = list(m.index[d == 1]), list(m.index[d == -1])
    if len(fins) < len(debuts): fins.append(m.index[-1])
    for a, b in zip(debuts, fins):
        if row: fig.add_vrect(x0=a, x1=b, fillcolor=couleur, line_width=0, layer="below", row=row, col=1)
        else: fig.add_vrect(x0=a, x1=b, fillcolor=couleur, line_width=0, layer="below")

# ---------------------------------------------------------------- portefeuille (titres, poids) — calcul inchangé
try: PF = portefeuille(E, C, TI, or_titres(O, D.get("titres"), asof, D.get("Mines d'or (GDX)", pd.Series(dtype=float)).loc[:asof], MARCHES["Mines d'or (GDX)"]["mini"]) if O else None, O, D.get("titres"), asof, ov=fige_or_vix(or_vix(D, asof, O), O, D.get("titres"), D.get("Mines d'or (GDX)", pd.Series(dtype=float)).loc[:asof], MARCHES["Mines d'or (GDX)"]["mini"], depuis=DEPLOIEMENT) if O else None)
except Exception: PF = None
RK = etat_risque()
try: ORD = ordres_calc(PF)
except Exception as ex: ORD = None; ORD_ERR = str(ex)
try: MOD = modele_calc()
except Exception as ex: MOD = dict(ok=False, err=str(ex))

@st.cache_data(show_spinner=False, max_entries=8)
def feux_du_jour(_D, asof_, cle_):
    """Feux de régime par marché (lecture, ne change pas les ordres)."""
    out = {}
    for n in MARCHES:
        if n not in _D or _D[n].empty: continue
        jeu = "matieres" if n in (GDXN, "Pétrolières (XLE)") else "actions"
        try:
            s = _D[n].loc[:asof_].dropna(); F = LEC.feux(_D, s, jeu)
            out[n] = dict(jeu=jeu, F=F, n=F["n"].iloc[-1], det=LEC.details_feux(_D, s, jeu))
        except Exception: pass
    return out
FX = feux_du_jour(D, asof, cle)
try:
    XL = LEC.series_lecture(D, D["NDX"], asof); n_ndx = FX.get("NDX", {}).get("n", np.nan); DECOR = LEC.decor(XL, n_ndx)
except Exception as ex: XL, DECOR = None, ("—", "mute", [])

# ================================================================ EN-TÊTE ET SYNTHÈSE
B_ = RK["B"]
k2_on = bool(B_ and B_["actif"])
sys_niv = "bad" if (RK["coupe"] or k2_on) else ("warn" if _exp else "ok")
sys_txt = ("ARRÊT" if RK["arret"] else "BREAK") if RK["coupe"] else ("BLOCAGE K2" if k2_on else ("À RÉVISER" if _exp else "NOMINAL"))
src_niv = "ok" if ok_src == len(SRC) else ("warn" if ok_src > 0 else "bad")
pill = lambda txt, niv: f'<span class="pill"><i style="background:{COUL[niv]}"></i>{txt}</span>'
md(f'<div class="cq-head"><div class="cq-brand"><span class="cq-logo">CYCLES<b>QUANT</b></span>'
   f'<span class="cq-date">Séance du <span class="num">{jour(asof)}</span>{(" · comparée au <span class=num>" + jour(R2[0]) + "</span>") if R2 else ""}</span></div>'
   f'<div class="cq-status">{pill(f"Système · {sys_txt}", sys_niv)}{pill(f"Données · {ok_src}/{len(SRC)} en direct · {quand:%d/%m %H:%M}", src_niv)}{pill(f"Statistiques · {mem_txt}", "mute")}</div></div>')
if _exp: md(f'<div class="small" style="margin:-6px 0 10px;color:{COUL["warn"]}">{point("warn")}À réviser : {" · ".join(_exp)}. Voir le journal de décisions.</div>')

nb_exe = sum(c["exe"] for c in ORD["cartes"]) if ORD else 0
inv_p = (1 - PF["part_cash"]) if PF else None
lab_d, niv_d, _ = DECOR
cells = [("Régime · lecture macro", lab_d, niv_d, f"feux Nasdaq {int(n_ndx) if n_ndx == n_ndx else '—'}/4 · brideur ×{fk(LEC.brideur(n_ndx)) if n_ndx == n_ndx else '—'}"),
         ("Exposition du modèle", f"{inv_p:.0%}" if inv_p is not None else "—", "info", f"cash {PF['part_cash']:.0%} · poids du {jour(PF['date_poids'])}" if PF else "poids indisponibles"),
         ("Décisions à la clôture", (f"{nb_exe} ordre{'s' if nb_exe > 1 else ''}" if nb_exe else "Aucun ordre"), "warn" if nb_exe else "ok", "à exécuter au cours de clôture" if nb_exe else "tenir les positions"),
         ("Risque", "K2 ACTIF" if k2_on else ("BREAK" if RK["coupe"] else "K2 éteint"), "bad" if (k2_on or RK["coupe"]) else "ok",
          ("capital " + pc(RK["dd"]) + " du plus haut") if RK["dd"] is not None else (f"S&P {pc(B_['ecart'])} / moyenne 40 sem." if B_ else "—")),
         ("Modèle · depuis le " + jour(DEPLOIEMENT, True), pc(MOD["perf"]) if MOD.get("ok") else "—", ("ok" if MOD["perf"] >= 0 else "bad") if MOD.get("ok") else "mute",
          (f"S&P {pc(MOD['sp'])} · Nasdaq {pc(MOD['ndx'])}" if MOD.get("ok") else "suivi à partir du déploiement"))]
md(strip(cells))

t_dec, t_pf, t_reg, t_mac, t_mk, t_hist = st.tabs(["Décisions", "Portefeuille", "Régime", "Macro", "Marchés", "Historique"])

# ================================================================ DÉCISIONS
def bandeau(txt, niv):
    return f'<div style="border:1px solid {COUL[niv]}55;background:{FOND[niv]};border-radius:10px;padding:11px 14px;margin:10px 0 4px;font-size:13px;color:{INK["hi"]}">{txt}</div>'

with t_dec:
    if RK["coupe"]:
        md(bandeau(f'<b style="color:{COUL["bad"]}">{"RÈGLE D’ARRÊT" if RK["arret"] else "BREAK"}</b> · capital à {pc(RK["dd"])} de son plus haut : tout couper. '
                   + ("Au-delà de −35 %, on arrête le système et on le réexamine." if RK["arret"] else "Retour au plus tôt 3 mois après, quand le S&P a clôturé deux fins de mois au-dessus de sa moyenne 10 mois."), "bad"))
    if k2_on:
        md(bandeau(f'<b style="color:{COUL["bad"]}">BLOCAGE K2</b> depuis le {B_["depuis"]:%d/%m/%Y} : aucune nouvelle entrée tech (SOX, Logiciel, NDX). L’or et l’or-VIX restent libres. Les positions ouvertes suivent leurs règles. '
                   f'Levée après {B_["semaines_requises"]} clôtures hebdomadaires de suite au-dessus de la moyenne 40 semaines du S&P ({B_["semaines_au_dessus"]}/{B_["semaines_requises"]}) — 8 tant que le décor de taux est allumé, 2 dès qu’il s’éteint.', "bad"))
    md(section("Ordres du jour", "à exécuter à la clôture, au cours de clôture, sans exception"))
    if not ORD:
        st.info("Ordres indisponibles : titres ou poids non calculés." + (f" ({ORD_ERR})" if "ORD_ERR" in globals() else ""))
    else:
        exe = [c for c in ORD["cartes"] if c["exe"]]; ctx = [c for c in ORD["cartes"] if not c["exe"]]
        def ligne_ordre(c, exe_):
            col = COUL[c["niv"]] if c["niv"] != "mute" else "#3a4558"
            fx = FX.get(c["n"]) if c["n"] in ("SOX", "Logiciel", "NDX") else None
            fl = ""
            if fx and fx["n"] == fx["n"]:
                k = LEC.brideur(fx["n"]); fl = (f'<div class="small" style="margin-top:8px">{feux_html([(a, bool(v)) for a, v in fx["F"].iloc[-1].drop("n").items()], 8)}'
                                                f'<span style="margin-left:8px">feux {int(fx["n"])}/4 · taille conseillée ×{fk(k)} (lecture, hors règle)</span></div>')
            tag = (f'<span class="badge" style="color:{col};background:{FOND[c["niv"]]};margin-left:8px">À EXÉCUTER</span>' if exe_ else "")
            return (f'<div class="ord {"exe" if exe_ else "ctx"}" style="--c:{col};--c2:{col}66;--f:{FOND[c["niv"]]}"><div class="o-l"><div class="lab">{c["nom"]}</div>'
                    f'<div class="o-act">{c["ordre"]}</div></div><div class="o-r">{c["det"]}{c["extra"]}{fl}</div></div>')
        if exe:
            md(f'<div class="lab" style="margin:2px 0 8px;color:{COUL["warn"]}">{len(exe)} ordre{"s" if len(exe) > 1 else ""} à exécuter</div>')
            for c in exe: md(ligne_ordre(c, True))
            md('<div class="lab" style="margin:16px 0 8px">Sans changement</div>')
        for c in ctx: md(ligne_ordre(c, False))
        md('<div class="small" style="margin:6px 0 0">Si ton portefeuille réel diffère du modèle, aligne-le sur lui à la clôture (sauf blocage K2 : aucune part tech nouvelle). Actions entières seulement : chaque quantité est arrondie à l’action inférieure et le reste reste en cash. '
           'Les quantités supposent le capital saisi dans la barre latérale ; sans capital, l’ordre donne les poids. Les feux de régime sont une lecture validée à part : ils ne changent pas les ordres.</div>')

    md(section("Demain · ce qui déclencherait un ordre", "à la prochaine clôture · niveaux connus dès ce soir · tu n’as rien à surveiller pendant la séance"))
    try:
        ND = ORDRE.niveaux_demain(E, O, PF, B_, ORD["pos1"] if ORD else {}, cap_hi, cap_now)
        def ligne_d(r):
            if r["niveau"] is None or r["niveau"] != r["niveau"]:
                return [f'<span class="t">{r["part"]}</span>', r["quoi"], f'<span style="color:{COUL[r["niv"]] if r["niv"] != "mute" else INK["sec"]}">{r["effet"]}</span>', "—", "—"]
            d = r["distance"]; proche = abs(d) < 0.03
            col = COUL["bad"] if proche and r["niv"] == "bad" else (COUL["warn"] if proche else INK["sec"])
            return [f'<span class="t">{r["part"]}</span>', r["quoi"], f'<span style="color:{COUL[r["niv"]]}">{r["effet"]}</span>',
                    f'<span class="num">{r["sens"]} {nb(r["niveau"], 2 if r["niveau"] < 1000 else 0)}{r["unite"]}</span>',
                    f'<span class="num" style="color:{col};font-weight:{600 if proche else 400}">{pc(d)}</span>' + (f' {chip("PROCHE", "warn")}' if proche else "")]
        ND = sorted(ND, key=lambda r: (np.nan_to_num(abs(r["distance"]), nan=9),))
        md(carte(table([("Part", "l"), ("Déclencheur", "l"), ("Effet", "l"), ("Niveau de clôture", "r"), ("Distance", "r")], [ligne_d(r) for r in ND], 760), "card", "padding:4px 6px"))
        np_ = sum(1 for r in ND if r["distance"] == r["distance"] and abs(r["distance"]) < 0.03)
        md(f'<div class="small" style="margin-top:6px">{np_} niveau{"x" if np_ > 1 else ""} à moins de 3 % du cours. Les entrées S5 et S7 ne se prévoient pas en niveau : l’alerte du soir les signale. '
           'K2 ne se juge qu’à la clôture du vendredi. Distance = écart entre le niveau et le dernier cours.</div>')
    except Exception as ex: st.caption(f"Niveaux de demain indisponibles : {ex}")

    if PF:
        md(section("Parts du portefeuille", f"poids revus le {jour(PF['date_poids'])} · cash {PF['part_cash']:.0%}"))
        def statut(txt, niv, det=""):
            return (f'<span style="white-space:nowrap;font-weight:600;font-size:12px;letter-spacing:.04em;color:{COUL[niv] if niv != "mute" else INK["sec"]}">{point(niv, 6)}{txt}</span>'
                    + (f'<div style="font-size:11px;color:{INK["mute"]};margin-top:2px">{det}</div>' if det else ""))
        ETX = {"porteur": "cycle porteur", "couteau_s5": "couteau (S5)", "couteau": "correction"}
        rows = []
        for n, p_ in PF["parts"].items():
            if n == "Or-VIX":
                ov = p_["ov"]
                cyc = statut("EN COURS", "ok", f'J+{ov["seances"]}') if ov.get("actif") else statut("EN ATTENTE", "mute")
                mini = statut(f'VIX {nb(ov["vix"], 1)}', "warn" if ov["pic"] >= 30 else "mute", f'plus haut 20 s. {nb(ov["pic"], 1)}')
                ens = (f'Sortie à la 126e séance (vers le {jour(ov["fin"])}) ou si GDX clôture sous {nb(ov["stop"])}' if ov.get("actif") else "VIX ≥ 30 puis reflux sous 85 % de son pic → mines")
            elif n == "Or":
                cyc = statut("INVESTIE", "ok") if O["investie"] else statut("EN ATTENTE", "mute")
                mini = statut(f'décor {sum(O["decor"].values())}/3', "ok" if sum(O["decor"].values()) == 3 else "mute", f'amorce {sum(O["amorce"].values())}/3 · budget mines {O["budget"]["part"]:.0%}')
                nv = O.get("niveaux") or {}
                ens = (f'Sortie si l’or recule de 13 % ({nb(nv.get("or_moins13"), 1)}) ou au stop de départ' if O["investie"] and nv.get("or_moins13") else "Entrée quand le décor est à 3/3, puis l’amorce à 3/3")
            else:
                e = E[n]; A = e["A"]; m = e["mini"]; t = TI.get(n) or {}
                cyc = statut("OUVERT", "ok", f'J+{e["cycle"]["seances"]}') if A["investie"] else statut("FERMÉ", "bad", "cycle terminé")
                if PF["interrupteur"] and A["investie"]: cyc += statut("INTERRUPTEUR", "bad")
                mini = statut(("CORRECTION " + pc(-m["ampleur"])) if m["phase"] == "correction" else ("HAUSSE " + pc(m["ampleur"])), "warn" if m["phase"] == "correction" else "ok",
                              "signal S5 actif" if e["S5"]["valide"] else "pas de S5 en cours")
                sortie = f' Le cycle se ferme sous {nb(A["niveau_sortie"])} ({pc(A["niveau_sortie"] / e["prix"] - 1)}).' if A["investie"] else ""
                if e["S5"]["valide"]: ens = f'Couteau sous {nb(e["S5"]["invalidation"])} ({pc(e["S5"]["invalidation"] / e["prix"] - 1)}) → ' + ("fin du trade S5, on garde le cœur." if A["investie"] else "cash.") + sortie
                elif A["investie"]: ens = "Prochain S5 → cœur." + sortie
                else: ens = "Prochain S7 (nouveau cycle) ou S5."
                if t.get("etat", "").startswith("CASH · PIC"): ens = "Retour au-dessus du plus haut d’avant la hausse effacée, ou au prochain S5."
            etat = (PF["parts"][n]["etat"] if n in ("Or", "Or-VIX") else (TI.get(n) or {}).get("etat", p_["etat"]))
            pos = statut(etat, "ok" if p_["dedans"] else "mute", " · ".join(p_["tient"]) if p_["dedans"] else "")
            w = p_["poids"]; ec = ETX.get(p_.get("etat_cycle"), ""); mu = nb(p_.get("mult", 1), 2).rstrip("0").rstrip(",")
            wmax = 0.25 if n == "Or" else 0.15 if n == "Or-VIX" else 0.5
            poids = (f'<span class="num" style="font-size:14px;font-weight:600;color:{INK["hi"] if p_["dedans"] else INK["mute"]}">{w:.0%}</span>'
                     f'<div style="height:3px;background:#1a2232;border-radius:2px;margin:5px 0 3px auto;width:72px"><div style="height:3px;width:{min(w / wmax, 1) * 100:.0f}%;background:{COUL["ok"] if p_["dedans"] else "#3a4558"};border-radius:2px"></div></div>'
                     f'<div style="font-size:10.5px;color:{INK["mute"]}">{"si entrée · " if not p_["dedans"] else ""}{ec} × {mu}{" · fin de cycle" if p_.get("fin_proche") else ""}</div>')
            fx = FX.get(n) if n in ("SOX", "Logiciel", "NDX") else None
            fcell = (f'{feux_html([(a, bool(v)) for a, v in fx["F"].iloc[-1].drop("n").items()], 8)}<div style="font-size:10.5px;color:{INK["mute"]};margin-top:4px">{int(fx["n"])}/4 · ×{fk(LEC.brideur(fx["n"]))}</div>'
                     if fx and fx["n"] == fx["n"] else f'<span style="color:{INK["mute"]}">—</span>')
            rows.append([f'<span class="t">{NOMP.get(n, n)}</span>', cyc, mini, pos, poids, fcell, f'<span style="color:{INK["sec"]};font-size:12px">{ens}</span>'])
        md(carte(table([("Part", "l"), ("A · Cycle", "l"), ("B · Mini-cycle", "l"), ("Position", "l"), ("Poids", "r"), ("Feux", "l"), ("Prochain déclencheur", "l")], rows, 980), "card", "padding:4px 6px"))
        try:
            acc_on, txt_p = poche_petrole(PF)
            with st.expander(f"Poche pétrole · ton arbitrage, hors système · accélération du Brent {'ALLUMÉE' if acc_on else 'éteinte'}"):
                md(f'<div class="txt">{txt_p}</div>')
        except Exception as ex: st.caption(f"Poche pétrole indisponible : {ex}")
        with st.expander("Comment lire les décisions"):
            md('<div class="txt"><b>A</b> dit si l’on peut être investi, <b>B</b> dit quand et quoi détenir : ces deux familles seules décident. '
               f'<b>Poids</b> : W1 de fin de mois ({jour(PF["date_poids"])}) × l’état du cycle de la part (cycle porteur × 1,5 ; couteau pris par un S5 × 0,5 ; correction sans S5 × 1 ; fin de cycle proche × 0,5 en plus), total investi ≤ 100 %, 50 % au plus par part et 25 % pour l’or tant qu’il n’a pas de trades réels, le reste en cash (allocation_cycles, limite_or). <b>Break</b> : capital à −30 % de son plus haut → tout couper ; blocage K2 (S&P sous sa moyenne 40 semaines en clôture du vendredi avec un décor de taux allumé) → aucune entrée tech nouvelle (l’or et l’or-VIX restent libres, k2_or), levé après 8 vendredis de suite au-dessus, ou 2 si le décor de taux s’est éteint (k2_duree · k2_levee_taux) ; −35 % → arrêt du système (break). '
               f'<b>Position</b> : cycle ouvert → cœur de 2 titres du dernier S5 (v7.4, décision du 05/12/2026 ; v7.0 : 1 titre). <b>Exécution</b> : à la clôture du jour du signal, par un ordre au cours de clôture (vers 21 h 40, heure de Paris, à vérifier selon ton courtier et l’heure d’été) ; les sorties sont des niveaux connus la veille (timing_entree). '
               f'<b>Or · rebond après panique</b> : quand le VIX a atteint 30 puis repasse sous 85 % de son pic, cœur de 2 mines, 15 % du capital au plus dans la limite or de 25 %, si la part or est dehors (K2 ne la bloque pas) ; vente 126 séances après ou si GDX perd 25 % (or_vix_risque). '
               f'<b>Feux</b> : 4 conditions de régime (inflation ≤ 3 %, moyenne 200 qui monte, dollar sous son plus haut d’un an, hausse sur 60 séances). 3 ou 4 vertes → taille pleine, 2 → moitié, 0 ou 1 → rien (boussole_feux.md). Lecture validée hors échantillon, affichée à côté des ordres sans les modifier.<br>'
               f'Poche hors stratégie, pour les excursions entre deux trades : {" · ".join(PF["defensif"])} (XLP au {PF["date_xlp"]}).</div>')

# ================================================================ PORTEFEUILLE
def perf_fig(v, periode):
    """Base 100 au début de la période : portefeuille modèle, S&P 500, Nasdaq 100 ; en bas, la baisse depuis le plus haut."""
    deb = {"Depuis le déploiement": v.index[0], "1 mois": v.index[-1] - pd.DateOffset(months=1), "3 mois": v.index[-1] - pd.DateOffset(months=3),
           "6 mois": v.index[-1] - pd.DateOffset(months=6), "1 an": v.index[-1] - pd.DateOffset(years=1)}[periode]
    x = v.loc[deb:]; x = 100 * x / x.iloc[0]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.74, 0.26], vertical_spacing=0.05)
    fig.add_hline(y=100, line=dict(color="#2a3446", width=1, dash="dot"), row=1, col=1)
    fins = []
    for nom_, ser, col_, w_, dash in [("S&P 500", D[SP], SERIE["sp"], 1.3, "solid"), ("Nasdaq 100", D.get("NDX"), SERIE["ndx"], 1.3, "solid")]:
        if ser is None: continue
        b = ser.loc[x.index[0]:x.index[-1]].dropna()
        if len(b) > 1:
            b = 100 * b / b.iloc[0]; fins.append((nom_, b.iloc[-1], col_))
            fig.add_trace(go.Scatter(x=b.index, y=b.values, name=nom_, line=dict(color=col_, width=w_, dash=dash), hovertemplate="%{y:.2f}<extra>" + nom_ + "</extra>"), 1, 1)
    fig.add_trace(go.Scatter(x=x.index, y=x.values, name="Portefeuille modèle", line=dict(color=SERIE["pf"], width=2.4), hovertemplate="%{y:.2f}<extra>Modèle</extra>"), 1, 1)
    fins.append(("Modèle", x.iloc[-1], SERIE["pf"]))
    for nom_, y_, col_ in fins:
        fig.add_annotation(x=x.index[-1], y=y_, text=f"<b>{nb(y_, 1)}</b>", showarrow=False, xanchor="left", xshift=6, font=dict(color=col_, size=11, family="JetBrains Mono"), row=1, col=1)
    dd = x / x.cummax() - 1
    fig.add_trace(go.Scatter(x=dd.index, y=dd.values * 100, name="Baisse depuis le plus haut", fill="tozeroy", fillcolor="rgba(229,83,75,.16)", line=dict(color=COUL["bad"], width=1),
                             hovertemplate="%{y:.1f} %<extra>baisse</extra>", showlegend=False), 2, 1)
    fig.update_layout(height=430, margin=dict(l=4, r=52, t=30, b=6), **LAYOUT); axes(fig)
    fig.update_yaxes(title_text="", row=1, col=1); fig.update_yaxes(ticksuffix=" %", row=2, col=1)
    return fig

def journal_evenements(j, tc, X=None):
    """Événements du journal : entrées, sorties, remplacements, ajustements, avec la suite donnée par les cours."""
    j = j.sort_values("date").reset_index(drop=True); ev = []
    REGLE = {"SOX": "cycle A + mini-cycle (S5 / S7)", "Logiciel": "cycle A + mini-cycle (S5 / S7)", "NDX": "cycle A + mini-cycle (S5 / S7)",
             "Or": "décor 3/3 puis amorce 3/3 · sorties or", "Or-VIX": "VIX ≥ 30 puis reflux · 126 séances ou GDX −25 %"}
    def suite(tks, d0, d1):
        r = []
        for t in tks:
            if t in tc:
                x = tc[t].loc[d0:d1].dropna()
                if len(x) > 1: r.append(x.iloc[-1] / x.iloc[0] - 1)
        return np.mean(r) if r else np.nan
    for i in range(len(j)):
        d = pd.Timestamp(j.date[i]); p1 = json.loads(j.positions[i]) if isinstance(j.positions[i], str) and j.positions[i] else {}
        p0 = json.loads(j.positions[i - 1]) if i > 0 and isinstance(j.positions[i - 1], str) and j.positions[i - 1] else {}
        for n in sorted(set(p0) | set(p1), key=lambda x: list(NOMP).index(x) if x in NOMP else 9):
            a, b = p0.get(n, []), p1.get(n, []); ta, tb = {t for t, _ in a}, {t for t, _ in b}; wa, wb = sum(w for _, w in a), sum(w for _, w in b)
            if i == 0 and b: typ, tks, niv = "Ouverture du suivi", sorted(tb), "info"
            elif b and not a: typ, tks, niv = "Entrée", sorted(tb), "ok"
            elif a and not b: typ, tks, niv = "Sortie", sorted(ta), "bad"
            elif a and b and ta != tb: typ, tks, niv = "Remplacement", sorted(tb - ta), "warn"
            elif a and b and abs(wb - wa) >= 0.005: typ, tks, niv = "Ajustement", sorted(tb), "info"
            else: continue
            # suite : jusqu'à la prochaine sortie de ces titres (ou la séance analysée)
            fin = pd.Timestamp(asof)
            for k in range(i + 1, len(j)):
                pk = json.loads(j.positions[k]) if isinstance(j.positions[k], str) and j.positions[k] else {}
                if not ({t for t, _ in pk.get(n, [])} & set(tks)): fin = pd.Timestamp(j.date[k]); break
            res = suite(tks, d, fin) if typ != "Sortie" else suite(tks, d, pd.Timestamp(asof))
            fx = np.nan
            if X is not None:
                try: fx = X.loc[:d].iloc[-1]
                except Exception: pass
            ev.append(dict(date=d, part=NOMP.get(n, n), type=typ, niv=niv, titres=", ".join(tks), poids=wb if b else wa, regle=REGLE.get(n, ""),
                           k2=bool(j.k2[i]) if "k2" in j and j.k2[i] == j.k2[i] else False, feux=fx, suite=res, fin=fin))
    return pd.DataFrame(ev)

with t_pf:
    if not MOD.get("ok"):
        md(section("Portefeuille modèle", f"le système appliqué à la lettre depuis le {jour(DEPLOIEMENT)}"))
        md(carte(f'<div class="txt">Suivi à partir du {jour(DEPLOIEMENT)} : la première ligne du journal s’écrit à la clôture de cette séance, la première performance à la suivante.'
                 + (f' <span class="small">({MOD["err"]})</span>' if MOD.get("err") else "") + '</div>', "card tight"))
    else:
        v, last = MOD["v"], MOD["last"]; cap = cap_now if cap_now > 0 else None
        rel_sp, rel_nd = MOD["perf"] - MOD["sp"], MOD["perf"] - MOD["ndx"]
        risque = ("BREAK" if RK["coupe"] else ("VIGILANCE" if (RK["dd"] is not None and RK["dd"] <= -0.20) or MOD["pire"] <= -0.20 else "NORMAL"))
        rniv = "bad" if risque == "BREAK" else ("warn" if risque == "VIGILANCE" else "ok")
        md(section("Portefeuille modèle", f"le système appliqué à la lettre depuis le {jour(DEPLOIEMENT)} · {len(v) - 1} séance{'s' if len(v) > 2 else ''}"))
        hero = (f'<div class="card" style="display:flex;gap:28px;align-items:flex-end;flex-wrap:wrap;padding:16px 18px">'
                f'<div><div class="lab">Performance depuis le déploiement</div><div class="num" style="font-size:38px;font-weight:600;line-height:1.1;margin-top:6px;color:{COUL["ok"] if MOD["perf"] >= 0 else COUL["bad"]}">{pc(MOD["perf"])}</div>'
                f'<div class="small">base 100 → <span class="num">{nb(v.iloc[-1], 2)}</span></div></div>'
                f'<div style="flex:1;min-width:280px">{kv("Contre le S&P 500 (" + pc(MOD["sp"]) + ")", pc(rel_sp), "ok" if rel_sp >= 0 else "bad")}'
                f'{kv("Contre le Nasdaq 100 (" + pc(MOD["ndx"]) + ")", pc(rel_nd), "ok" if rel_nd >= 0 else "bad")}'
                f'{kv("Pire baisse du modèle · break à −30 %", pc(MOD["pire"]), "warn" if MOD["pire"] < -0.10 else None)}</div>'
                f'<div style="flex:1;min-width:240px">{kv("Investi / cash", f"{nb(MOD["inv"] * 100, 0)} % / {nb((1 - MOD["inv"]) * 100, 0)} %")}'
                f'{kv("Capital saisi", (f"{cap:,.0f} $".replace(",", " ") if cap else "—"))}'
                f'{kv("État du risque", risque + (f" · capital {pc(RK["dd"])}" if RK["dd"] is not None else ""), rniv)}</div></div>')
        md(hero)
        opts = ["Depuis le déploiement"] + [p for p, mo in [("1 mois", 1), ("3 mois", 3), ("6 mois", 6), ("1 an", 12)] if v.index[-1] - pd.DateOffset(months=mo) > v.index[0]]
        per = st.segmented_control("Période", opts, default=opts[0], key="pf_per", label_visibility="collapsed") or opts[0]
        if len(v) > 1:
            md(f'<div class="small" style="margin:6px 0 -6px">Base 100 au début de la période · en bas : baisse du modèle depuis son plus haut</div>')
            st.plotly_chart(perf_fig(v, per), width="stretch", config=CFG)
        else: md('<div class="small">La courbe apparaît après la deuxième séance du journal.</div>')
        # ---- positions et répartition
        tc = MOD["tc"]; jj = MOD["j"].sort_values("date").reset_index(drop=True)
        def entree(t):
            d0 = None
            for k in range(len(jj) - 1, -1, -1):
                pk = json.loads(jj.positions[k]) if isinstance(jj.positions[k], str) and jj.positions[k] else {}
                if any(t == x for L in pk.values() for x, _ in L): d0 = pd.Timestamp(jj.date[k])
                else: break
            return d0
        md(section("Positions", "dernière clôture du journal"))
        rows = []; alloc = {}
        for n, L in last.items():
            for t, w in L:
                x = tc[t].loc[DEPLOIEMENT:pd.Timestamp(asof)].dropna() if t in tc else pd.Series(dtype=float)
                d0 = entree(t); p0 = tc[t].loc[:d0].dropna().iloc[-1] if (d0 is not None and t in tc and len(tc[t].loc[:d0].dropna())) else np.nan
                pr = x.iloc[-1] if len(x) else np.nan; perf_t = pr / p0 - 1 if p0 == p0 and pr == pr else np.nan
                q = int(w * cap // pr) if cap and pr == pr else None
                alloc[NOMP.get(n, n)] = alloc.get(NOMP.get(n, n), 0) + w
                rows.append([f'<span class="t">{t}</span>', NOMP.get(n, n), f'<span class="num">{nb(w * 100, 1)} %</span>',
                             f'<span class="num">{q if q is not None else "—"}</span>', f'<span class="num">{(f"{q * pr:,.0f} $".replace(",", " ")) if q is not None else "—"}</span>',
                             f'<span class="num">{nb(pr) if pr == pr else "—"}</span>',
                             f'<span class="num" style="color:{COUL["ok"] if perf_t >= 0 else COUL["bad"]}">{pc(perf_t)}</span>' if perf_t == perf_t else "—",
                             f'<span class="small">{jour(d0) if d0 is not None else "—"}</span>', chip("DÉTENU", "ok")])
        if rows:
            md(carte(table([("Ticker", "l"), ("Part", "l"), ("Poids", "r"), ("Quantité", "r"), ("Valeur", "r"), ("Cours", "r"), ("Depuis l’entrée", "r"), ("Entrée", "l"), ("Statut", "l")], rows, 760), "card", "padding:4px 6px"))
        else: md(carte('<div class="txt">Aucune position : le modèle est entièrement en cash.</div>', "card tight"))
        cash_w = max(0.0, 1 - MOD["inv"]); seg = list(alloc.items()) + [("Cash", cash_w)]
        palette = ["#6e9bf5", "#c08ad8", "#5ec4d6", "#d9b54a", "#e98a4e", "#2a3446"]
        barre = "".join(f'<div title="{k} {w:.0%}" style="width:{w * 100:.2f}%;background:{palette[i] if k != "Cash" else "#2a3446"};height:10px"></div>' for i, (k, w) in enumerate(seg) if w > 0)
        leg = "".join(f'<span style="margin-right:16px;white-space:nowrap"><i style="display:inline-block;width:8px;height:8px;border-radius:2px;background:{palette[i] if k != "Cash" else "#2a3446"};margin-right:6px"></i>{k} <span class="num" style="color:{INK["hi"]}">{w:.0%}</span></span>' for i, (k, w) in enumerate(seg) if w > 0)
        md(f'<div class="lab" style="margin:16px 0 8px">Répartition du capital</div><div style="display:flex;gap:2px;border-radius:3px;overflow:hidden">{barre}</div><div class="small" style="margin-top:8px">{leg}</div>')
        # ---- journal des décisions
        md(section("Journal des décisions", "écrit chaque soir par le système · la suite = évolution des titres jusqu’à leur sortie ou la séance analysée"))
        try:
            FN = FX.get("NDX", {}).get("F")
            EV = journal_evenements(MOD["j"], tc, FN["n"] if FN is not None else None)
        except Exception as ex: EV = pd.DataFrame(); st.caption(f"Journal indisponible : {ex}")
        if len(EV):
            c1, c2 = st.columns([1.3, 1])
            fp = c1.multiselect("Parts", sorted(EV.part.unique()), default=[], placeholder="Toutes les parts")
            ft = c2.multiselect("Type", ["Ouverture du suivi", "Entrée", "Sortie", "Remplacement", "Ajustement"], default=[], placeholder="Tous les types")
            msk = pd.Series(True, index=EV.index)
            if fp: msk &= EV.part.isin(fp)
            if ft: msk &= EV.type.isin(ft)
            q = EV[msk].sort_values("date", ascending=False)
            h = ""
            for _, r in q.iterrows():
                sui = (f'<span class="num" style="color:{COUL["ok"] if r.suite >= 0 else COUL["bad"]}">{pc(r.suite)}</span>' + (" pour les titres vendus, depuis la sortie" if r.type == "Sortie" else (" jusqu’au " + jour(r.fin, True))))  if r.suite == r.suite else "—"
                h += (f'<div class="ev" style="--c:{COUL[r.niv]}"><div class="row" style="justify-content:flex-start;gap:10px;flex-wrap:wrap"><span class="num small" style="color:{INK["hi"]}">{jour(r.date)}</span>'
                      f'{badge(r.type.upper(), r.niv)}<b style="color:{INK["hi"]};font-size:13px">{r.part}</b><span class="txt">{r.titres} · {nb(r.poids * 100, 1)} %</span></div>'
                      f'<div class="small" style="margin-top:4px">Règle : {r.regle} · régime : K2 {"actif" if r.k2 else "éteint"}' + (f' · feux Nasdaq {int(r.feux)}/4' if r.feux == r.feux else "") + f' · suite : {sui}</div></div>')
            md(f'<div class="tl">{h}</div>' if h else '<div class="small">Aucun événement pour ces filtres.</div>')
            with st.expander("Journal brut"):
                st.dataframe(MOD["j"].sort_values("date", ascending=False), hide_index=True, width="stretch", height=300)
        else: md('<div class="small">Aucun événement dans le journal.</div>')

# ================================================================ RÉGIME (climat du mini-cycle)
def bloc_cycle(e, st_):
    cy = e["cycle"]; A = e["A"]; pr = rang(cy["seances"], st_["cycle_seances"])
    if A["investie"]:
        return (f'<div class="small"><span style="color:{COUL["ok"]};font-weight:600">CYCLE OUVERT · J+{cy["seances"]}</span> · {pc(cy["gain_actuel"], 0)} depuis le creux · plus long que {pc(pr, 0, False)} des cycles</div>'
                f'{bar(cy["recul_x_seuil"], "warn" if cy["recul_x_seuil"] >= 0.5 else "ok", 1.0)}'
                f'<div class="small" style="margin-top:4px">recul {pc(cy["recul"])} · {pc(cy["recul_x_seuil"], 0, False)} du chemin vers la sortie ({nb(A["niveau_sortie"])})</div>')
    return f'<div class="small"><span style="color:{COUL["bad"]};font-weight:600">CYCLE FERMÉ</span> · attente d’un S7 (dernier : {jour(e["dernier_S7"])})</div>'

def bloc_mini(e, lois):
    m = e["mini"]
    if m["phase"] == "correction":
        d = next(l for l in lois if l["titre"].startswith("Loi du VIX · durée")); j = d["jauge"]
        c_ = next(l for l in lois if l["titre"] == "Creux ou continuation ?")
        return (f'<div class="small"><span style="color:{COUL["warn"]};font-weight:600">MINI-CORRECTION · S{m["seances"]}</span> · {pc(-m["ampleur"])} (au pire {pc(-m["ampleur_max"])}, {nb(m["x_seuil_max"])} seuil)</div>'
                f'{bar(j[0] / j[1], d["niveau"], j[2] / j[1], (j[3][0] / j[1], j[3][1] / j[1]))}'
                f'<div class="small" style="margin-top:4px">loi du VIX : fin entre {j[3][0]:.0f} et {j[3][1]:.0f} séances · {c_["valeur"]}</div>')
    d = next(l for l in lois if l["titre"] == "Dynamique de la mini-hausse"); j = d["jauge"]; c_ = next(l for l in lois if l["titre"] == "Bascule en correction ?")
    return (f'<div class="small"><span style="color:{COUL["ok"]};font-weight:600">MINI-HAUSSE · {m["seances"]} S.</span> · {pc(m["ampleur"])} depuis le creux, {pc(-m["retombee"])} du plus haut</div>'
            f'{bar(j[0], d["niveau"], 1.0, j[3])}<div class="small" style="margin-top:4px">bascule sous {nb(m["niveau_bascule"])} · {c_["valeur"].split(" ")[0]} des cas en 10 séances</div>')

with t_reg:
    vx, q8 = C["vix"], C["vix_q80"]; dE = C["seances_depuis_e80"]; vm5 = C["vix_max5"]
    if vx >= 30: pe, pn = "PANIQUE", "bad"
    elif dE is not None and dE <= 7: pe, pn = "FENÊTRE DE CREUX", "ok"
    elif vx >= q8 and vx >= 0.95 * vm5: pe, pn = "PEUR QUI MONTE", "warn"
    elif vx >= q8 and vx <= SEUIL["reflux"] * vm5: pe, pn = "PEUR QUI REFLUE", "ok"
    elif vx >= q8: pe, pn = "PEUR ÉLEVÉE", "warn"
    else: pe, pn = "CALME", "ok"
    aD, bD, _ = (ST.get("NDX") or ST[SP])["duree"]
    u = C["dollar_10s"]; ruee = bool(C["dollar_ruee_20s"])
    try: RV = revue_calc()
    except Exception as ex: RV = None; st.caption(f"Revue du vendredi indisponible : {ex}")
    fam_c, fam_d = alertes_decor(PF)
    # ---- panneau de diagnostic : favorable / vigilance / bloquant
    fav, vig, blo = [], [], []
    def it(nom, val, det=""): return (nom, val, det)
    if RK["coupe"]: blo.append(it("Break du capital", pc(RK["dd"]), "tout couper"))
    elif RK["dd"] is not None and RK["dd"] <= -0.20: vig.append(it("Capital sous son plus haut", pc(RK["dd"]), "break à −30 %"))
    elif RK["dd"] is not None: fav.append(it("Capital", pc(RK["dd"]), "loin du break (−30 %)"))
    if B_:
        (blo if B_["actif"] else fav).append(it("K2 · blocage tech", "ACTIF" if B_["actif"] else "éteint", f'S&P {pc(B_["ecart"])} contre sa moyenne 40 semaines'))
        (vig if B_["decor"] else fav).append(it("Décor de taux", "allumé" if B_["decor"] else "éteint",
                                                f'10 ans {sgn(B_["taux10_6m"], 2, " pt")} / 6 mois · Fed {sgn(B_["fed_12m"], 2, " pt")} / 12 mois · réel {sgn(B_["taux_reel_12m"], 2, " pt")} / 12 mois'))
    {"ok": fav, "warn": vig, "bad": vig}[pn].append(it("Peur · VIX", f"{nb(vx, 1)} · {pe.lower()}", f"seuil de peur {nb(q8, 1)} · correction type ≈ {aD * (vx / 20) ** bD:.0f} séances"))
    (vig if ruee else fav).append(it("Dollar · 10 séances", pc(u, 2), "ruée : 57-74 % des creux deviennent des couteaux" if ruee else "pas de ruée (seuil +1,14 %)"))
    lab_d, niv_d, crit_d = DECOR
    {"ok": fav, "warn": vig, "bad": vig}[niv_d].append(it("Décor macro · ta lecture", lab_d, f"feux Nasdaq {int(n_ndx) if n_ndx == n_ndx else '—'}/4 · détail dans l’onglet Macro"))
    for n_, on in fam_c:
        if on: vig.append(it(n_, "allumé", "tension de fin de cycle · contexte"))
    for n_, on in fam_d:
        if on: fav.append(it(n_, "allumé", "climat de creux · rebond mesuré"))
    if not any(on for _, on in fam_c): fav.append(it("Tension de fin de cycle", f"0/{len(fam_c)}", "aucune alerte"))
    def col_diag(titre, niv, L):
        h = "".join(f'<div class="di"><div class="n">{a}<small>{c}</small></div><div class="v">{b}</div></div>' for a, b, c in L) or f'<div class="small" style="padding:6px 0">Aucun.</div>'
        return f'<div style="border-top:2px solid {COUL[niv]}"><div class="dh" style="color:{COUL[niv]}"><span>{titre}</span><span class="num">{len(L)}</span></div>{h}</div>'
    md(section("Diagnostic du régime", "ce qui porte, ce qui inquiète, ce qui bloque"))
    md(f'<div class="diag">{col_diag("Conditions favorables", "ok", fav)}{col_diag("Vigilance", "warn", vig)}{col_diag("Signaux bloquants", "bad", blo)}</div>')
    # ---- climat du mini-cycle : jauges
    md(section("Climat du mini-cycle", "VIX et dollar · lus à chaque séance"))
    c1, c2, c3 = st.columns(3)
    with c1: md(carte(f'<div class="row"><span class="lab">Peur · VIX</span>{badge(pe, pn)}</div><div class="row" style="align-items:flex-end;margin-top:6px"><div class="big num">{nb(vx, 1)}</div>{jauge(vx, 45, pn, q8, 110)}</div>'
                      f'<div class="small">seuil de peur {nb(q8, 1)} · à ce VIX, une correction du Nasdaq dure ≈ {aD * (vx / 20) ** bD:.0f} séances</div>' + (delta(f"{d2} : {nb(C2['vix'], 1)} ({dnum(vx, C2['vix'])})") if R2 else "")))
    with c2: md(carte(f'<div class="row"><span class="lab">Dollar · 10 séances</span>{badge("RUÉE" if ruee else "CALME", "bad" if ruee else "ok")}</div><div class="row" style="align-items:flex-end;margin-top:6px"><div class="big num">{pc(u, 2)}</div>{jauge(max(u, 0), 0.02, "bad" if ruee else "ok", 0.0114, 110)}</div>'
                      f'<div class="small">une ruée (≥ +1,14 %) transforme 57-74 % des creux en couteaux</div>' + (delta(f"{d2} : {pc(C2['dollar_10s'], 2)}") if R2 else "")))
    with c3:
        if B_:
            md(carte(f'<div class="row"><span class="lab">S&P · moyenne 40 semaines</span>{badge("K2 ACTIF" if B_["actif"] else "K2 ÉTEINT", "bad" if B_["actif"] else "ok")}</div><div class="row" style="align-items:flex-end;margin-top:6px"><div class="big num" style="color:{COUL["warn"] if B_["ecart"] < 0.03 else INK["hi"]}">{pc(B_["ecart"])}</div>'
                     f'<div class="small num" style="text-align:right">{nb(B_["sp"], 0)}<br>contre {nb(B_["m40"], 0)}</div></div>'
                     f'<div class="small" style="margin-top:6px">K2 s’allume si le S&P clôture le vendredi sous sa moyenne 40 semaines avec un décor de taux allumé'
                     + (f' · {B_["semaines_au_dessus"]}/{B_["semaines_requises"]} vendredis au-dessus' if B_["actif"] else "") + '</div>'))
    if RV:
        Bv = RV["B"]
        with st.expander(f"Revue du vendredi {jour(RV['v'])} · K2 {'ALLUMÉ' if Bv and Bv['actif'] else 'éteint'} · creux : {', '.join(n for n, on, _ in RV['fam_d'] if on) or 'aucun'}"):
            md(f'<div class="txt"><b>K2 (règle)</b> : {"allumé" if Bv and Bv["actif"] else "éteint"} — S&P {nb(Bv["sp"], 0) if Bv else "—"} contre sa moyenne 40 semaines {nb(Bv["m40"], 0) if Bv else "—"}'
               + (f' · {Bv["semaines_au_dessus"]}/{Bv["semaines_requises"]} vendredis au-dessus (8 si le décor de taux est allumé, 2 s’il est éteint)' if Bv and Bv["actif"] else "") + f' · décor de taux {"allumé" if Bv and Bv["decor"] else "éteint"}. '
               f'<span class="small">K2 mensuel (ancien, pour comparaison) : {"allumé" if RV["Bm"] and RV["Bm"]["actif"] else "éteint"}.</span><br>'
               '<b>Creux (à regarder)</b> : ' + " · ".join(f'{n} <b style="color:{COUL["ok"] if on else INK["txt"]}">{"ALLUMÉ" if on else "non"}</b>' + (f' <span class="small">({d})</span>' if on else "") for n, on, d in RV["fam_d"]) + "<br>"
               '<span class="small"><b>Tension (contexte, sans pouvoir d’annonce)</b> : ' + " · ".join(f'{n} {"●" if on else "○"}' for n, on in RV["fam_c"]) + ". Marge et 13F au rythme de leur publication.</span>"
               + (f'<div class="small" style="margin-top:6px;color:{COUL["warn"]}">Défensives en tête depuis le {jour(RV["dft"][1])} : XLP a battu le S&P de {pc(RV["dft"][2])} sur 21 séances alors que la tech était encore haute. '
                  'Depuis 1999 (14 cas), le NDX a perdu au moins 10 % dans les 3 mois une fois sur deux, contre 15 % en temps normal. Piste, pas règle : regarder K2 et le décor de taux, ne pas vendre sur ce seul signal.</div>' if RV["dft"][0] else "") + "</div>")
    # ---- marchés : cycle et mini-cycle
    def comptes(E_, C_):
        nA = sum(e["A"]["investie"] for e in E_.values()); s5 = [n for n, e in E_.items() if e["S5"]["valide"]]
        p4 = [n for n, e in E_.items() if e["P4"]["seances"] is not None and e["P4"]["seances"] <= 10]
        nr = [n for n, e in E_.items() if e["mini"]["phase"] == "correction" and e["mini"]["x_seuil_max"] >= SEUIL["approche"]]
        return nA, s5, p4, nr
    nA, nS5, nP4, nNR = comptes(E, C)
    md(section("Marchés · cycle et mini-cycle", f"{nA} cycle{'s' if nA > 1 else ''} ouvert{'s' if nA > 1 else ''} · {len(nS5)} S5 actif{'s' if len(nS5) > 1 else ''} · cône = carte des prix à 10 séances (80 %)"))
    lignes = ""
    for n in E:
        e = E[n]; vtxt, vniv, raison = V[n]; s = e["s"]; ch1 = s.iloc[-1] / s.iloc[-2] - 1
        chips = (chip("S5 ACTIF", "ok") if e["S5"]["valide"] else "") + (chip(f"P4 J+{e['P4']['seances']}", "warn") if n in nP4 else "") + (chip("NON-RETOUR PROCHE", "bad") if n in nNR else "")
        cc = next((l for l in LO[n] if l["titre"] in ("Creux ou continuation ?", "Bascule en correction ?")), None)
        if cc and cc["titre"] == "Creux ou continuation ?": chips += chip(cc["valeur"], cc["niveau"])
        dl = ""
        if R2 and n in E2:
            e2 = E2[n]; v2 = V2[n]
            dl = delta(f"{d2} : {v2[0].lower()} → {vtxt.lower()} · cours {pc(e['prix'] / e2['prix'] - 1)} · "
                       + (f"mini-{e2['mini']['phase']} {nb(e2['mini']['x_seuil_max'] if e2['mini']['phase'] == 'correction' else e2['mini']['x_seuil'])} seuil"))
        spk = sparkline(s.iloc[-126:].values, vniv if vniv in ("ok", "bad", "warn") else "info", w=220, h=44, bandes=e["bande80"][10])
        fx = FX.get(n); fh = (f'<div style="margin-top:6px">{feux_html([(a, bool(v)) for a, v in fx["F"].iloc[-1].drop("n").items()], 7)}<span class="small" style="margin-left:6px">feux {int(fx["n"])}/4</span></div>'
                             if fx and fx["n"] == fx["n"] else "")
        lignes += (f'<div class="mk"><div><div class="lab">{n}</div><div class="nm">{COURT[n]}</div><div class="row" style="justify-content:flex-start;gap:8px;margin-top:4px"><span class="num" style="font-size:16px;color:{INK["hi"]}">{nb(e["prix"])}</span>'
                   f'<span class="num small" style="color:{COUL["ok"] if ch1 >= 0 else COUL["bad"]}">{pc(ch1)}</span></div></div>'
                   f'<div>{spk}</div>'
                   f'<div>{badge(vtxt, vniv)}<div class="small" style="margin-top:6px">{raison}</div>{fh}</div>'
                   f'<div>{"" if n == GDXN else bloc_cycle(e, ST[n])}</div>'
                   f'<div>{bloc_mini(e, LO[n])}<div style="margin-top:6px">{chips}</div>{dl}</div></div>')
    md(carte(lignes, "card", "padding:2px 4px"))

# ================================================================ MACRO · LECTURE DU TRADER
def mfig(traces, h=250, ref=None, zones_=None, suffix="", rng=None, zone_mask=None):
    """Petit graphique lisible : une question, un indicateur, ses seuils. ref = [(y, texte, couleur)] ; zones_ = [(y0, y1, couleur)]."""
    fig = go.Figure()
    for y0, y1, colz in (zones_ or []): fig.add_hrect(y0=y0, y1=y1, fillcolor=colz, line_width=0, layer="below")
    if zone_mask is not None: zones(fig, zone_mask[0], zone_mask[1])
    for t in traces: fig.add_trace(t)
    for y, txt, colr in (ref or []):
        fig.add_hline(y=y, line=dict(color=colr, width=1, dash="dot"))
        fig.add_annotation(xref="paper", x=0, y=y, text=txt, showarrow=False, xanchor="left", yanchor="bottom", font=dict(color=colr, size=10))
    fig.update_layout(height=h, margin=dict(l=4, r=44, t=8, b=4), showlegend=len(traces) > 1, **LAYOUT); axes(fig)
    fig.update_layout(legend=dict(y=1.02, yanchor="bottom"))
    if suffix: fig.update_yaxes(ticksuffix=suffix)
    if rng: fig.update_yaxes(range=rng)
    return fig

def entete_q(num, titre, valeur, niv, det):
    c = COUL[niv] if niv in ("ok", "warn", "bad") else INK["hi"]
    return (f'<div style="display:flex;justify-content:space-between;align-items:flex-end;gap:10px;margin:22px 0 2px;padding-top:12px;border-top:1px solid #1a2232">'
            f'<div><div class="lab" style="font-size:11.5px;color:#c9cfda">{(num + " · ") if num else ""}{titre}</div><div class="small" style="margin-top:3px;font-size:12.5px">{det}</div></div>'
            f'<div class="num" style="font-size:22px;color:{c};white-space:nowrap">{valeur}</div></div>')

with t_mac:
    if XL is None: st.info("Lecture macro indisponible.")
    else:
        L = XL.iloc[-1]; lab_d, niv_d, crit_d = DECOR
        md(section("Décor du jour", "ma lecture : le décor fixe l’exposition, le prix fixe le moment"))
        GR = {"FAVORABLE": "50 à 70 % en une séance ; si la séance suivante est positive, le reste.", "ILLISIBLE": "Réduire, ne pas chercher à gagner ; attendre un signal d’un sens.",
              "DÉGRADÉ": "Cash ; ne pas ajouter avant un retour du décor.", "PANIQUE": "Ne pas vendre dans la panique ; entrer quand le VIX reflue.", "PANIQUE · ENTRER AU REFLUX": "Le VIX reflue sous 85 % de son pic : c’est la fenêtre d’entrée."}
        crit_h = "".join(f'<div class="di"><div class="n">{point("bad" if on else "mute", 6)}{c_}</div><div class="v">{v_}</div></div>' for c_, on, v_ in crit_d)
        sous200 = {n: bool(E[n]["s"].iloc[-1] < E[n]["s"].iloc[-200:].mean()) for n in ["SOX", "Logiciel", "NDX", SP] if n in E}
        s2 = ", ".join(COURT[n] for n, v_ in sous200.items() if v_)
        c1, c2 = st.columns([1, 1.35])
        with c1: md(carte(f'<div class="lab">Lecture assistée de la grille</div><div style="margin:10px 0 8px">{badge(lab_d, niv_d, True)}</div>'
                          f'<div class="txt">{GR.get(lab_d, "")}</div>'
                          f'<div class="small" style="margin-top:10px">Sous la moyenne 200 jours : cash, quelle que soit la lecture.' + (f' Aujourd’hui sous la moyenne 200 : <b style="color:{COUL["bad"]}">{s2}</b>.' if s2 else " Aucun indice actions n’est sous sa moyenne 200.") + '</div>'
                          '<div class="small" style="margin-top:6px">C’est toi qui tranches : ma lecture n’a battu la règle 200 jours qu’appliquée avec jugement (assertions_macro, clone).</div>'))
        with c2: md(carte(f'<div class="lab" style="margin-bottom:6px">Ce que la grille regarde</div>{crit_h}'))
        # ---- feux de régime
        md(section("Feux de régime", "4 conditions par marché · 3-4 vertes → taille pleine, 2 → moitié, 0-1 → rien · lecture validée, n’agit pas sur les ordres"))
        rows = []
        for n, fx in FX.items():
            if fx["n"] != fx["n"]: continue
            k = LEC.brideur(fx["n"]); kn = "ok" if k == 1 else ("warn" if k == 0.5 else "bad")
            cells_ = []
            for a, v_ in fx["F"].iloc[-1].drop("n").items():
                val, aide = fx["det"].get(a, ("", ""))
                cells_.append(f'{point("ok" if v_ else "mute", 7)}<span class="num" style="color:{INK["hi"] if v_ else INK["sec"]}">{val}</span><div style="font-size:10.5px;color:{INK["mute"]};margin-top:2px">{a}</div>')
            rows.append([f'<span class="t">{COURT[n]}</span><div style="font-size:10.5px;color:{INK["mute"]}">{"feux actions" if fx["jeu"] == "actions" else "feux matières"}</div>', *cells_,
                         f'<span class="num" style="font-size:15px;color:{COUL[kn]}">{int(fx["n"])}/4</span>', badge(f"×{fk(k)}", kn)])
        md(carte(table([("Marché", "l"), ("Feu 1", "l"), ("Feu 2", "l"), ("Feu 3", "l"), ("Feu 4", "l"), ("Verts", "r"), ("Taille", "r")], rows, 900), "card", "padding:4px 6px"))
        md('<div class="small" style="margin-top:6px">Actions : inflation ≤ 3 % · moyenne 200 qui monte sur 60 séances · dollar large à plus de 0,5 % sous son plus haut d’un an · hausse sur 60 séances. '
           'Matières (mines, pétrolières) : taux réel 10 ans en baisse sur 63 séances · moyenne 200 qui monte · dollar à plus de 1 % sous son plus haut d’un an · hausse sur 20 séances. '
           'Or : aucun feu n’aide (feux_matieres). Sur 1996-2026, la Boussole bridée par les feux garde ≈ le rendement et réduit la pire baisse de −39 % à −30 % depuis 2011 (boussole_feux).</div>')
        # ---- période commune
        md(section("Les cinq questions", "dans l’ordre, à chaque séance"))
        PM = {"6 mois": 126, "1 an": 252, "3 ans": 756, "10 ans": 2520}
        per = st.segmented_control("Période des graphiques", list(PM), default="1 an", key="mac_per", label_visibility="collapsed") or "1 an"
        Xp = XL.iloc[-PM[per]:]
        # ---- tableau des indicateurs, à la manière du simulateur
        IND = [("Moteur", "Taux 10 ans", "taux10", "%", 2), ("Moteur", "Dollar large", "dollar", "", 2), ("Moteur", "Brent", "brent", "$", 1),
               ("Contexte", "Inflation (CPI, 1 an)", "inflation", "%", 1), ("Contexte", "Taux réel 10 ans", "reel", "%", 2), ("Contexte", "Taux Fed", "fed", "%", 2),
               ("Pouls", "VIX", "vix", "", 1), ("Pouls", "Nasdaq 100", "ndx", "", 0)]
        trows = []
        for g_, lib, k_, u_, d_ in IND:
            s_ = XL[k_].dropna()
            if s_.empty: continue
            ch = lambda n_: (s_.iloc[-1] - s_.iloc[-1 - n_]) if len(s_) > n_ else np.nan
            pct = k_ in ("dollar", "brent", "ndx")
            chp = lambda n_: (s_.iloc[-1] / s_.iloc[-1 - n_] - 1) * 100 if len(s_) > n_ else np.nan
            f_ = chp if pct else ch
            trows.append({"Groupe": g_, "Indicateur": lib, "Valeur": round(float(s_.iloc[-1]), d_), "Δ 1 mois": f_(21), "Δ 3 mois": f_(63), "Δ 1 an": f_(252),
                          "Unité Δ": "%" if pct else "pt", "250 séances": [float(x) for x in s_.iloc[-250:].values]})
        st.dataframe(pd.DataFrame(trows), hide_index=True, width="stretch", row_height=72, height=72 * len(trows) + 40, column_config={
            "250 séances": st.column_config.LineChartColumn("250 séances", width="large"), "Groupe": st.column_config.TextColumn(width="small"), "Valeur": st.column_config.NumberColumn(format="%.2f"),
            "Δ 1 mois": st.column_config.NumberColumn(format="%+.2f"), "Δ 3 mois": st.column_config.NumberColumn(format="%+.2f"), "Δ 1 an": st.column_config.NumberColumn(format="%+.2f"),
            "Unité Δ": st.column_config.TextColumn(width="small")})
        md('<div class="small" style="margin:-4px 0 6px">Les variations sont en points pour les taux, l’inflation et le VIX, en % pour le dollar, le Brent et le Nasdaq.</div>')
        # 1 · moteur
        t10 = Xp.taux10.dropna()
        q1, q2 = st.columns(2)
        with q1:
            niv1 = "bad" if L.taux10 >= 4.8 else ("warn" if L.taux10 >= 4.4 else ("ok" if L.taux10 <= 4.0 else "info"))
            md(entete_q("1", "Le moteur · taux 10 ans", f"{nb(L.taux10, 2)} %", niv1, "zone d’achat sous 3,5-4 · alerte 4,4-4,5 · pas d’entrée au-dessus de 4,8"))
            st.plotly_chart(mfig([go.Scatter(x=t10.index, y=t10.values, name="Taux 10 ans", line=dict(color=SERIE["taux"], width=1.7), hovertemplate="%{y:.2f} %<extra>10 ans</extra>")],
                                 zones_=[(0, 4.0, "rgba(63,185,127,.07)"), (4.4, 4.5, "rgba(227,165,59,.12)"), (4.8, 20, "rgba(229,83,75,.08)")],
                                 ref=[(4.0, "zone d’achat ≤ 4", COUL["ok"]), (4.8, "pas d’entrée ≥ 4,8", COUL["bad"])], suffix=" %",
                                 rng=[min(t10.min(), 3.4) - 0.1, max(t10.max(), 4.9) + 0.1]), width="stretch", config=CFG)
        # 2 · seuil du dollar
        with q2:
            dl_, dh_ = Xp.dollar.dropna(), Xp.dollar_haut6m.dropna()
            fr = bool(L.dollar >= 0.995 * L.dollar_haut6m)
            md(entete_q("2", "Le seuil le plus fiable · dollar", f"{pc(L.dollar / L.dollar_haut6m - 1)}", "bad" if fr else "ok",
                        "plus haut des derniers mini-cycles (6 mois) " + ("FRANCHI : baisses plus profondes" if fr else "non franchi : le système a de l’inertie")))
            st.plotly_chart(mfig([go.Scatter(x=dh_.index, y=dh_.values, name="Plus haut 6 mois", line=dict(color="#5d6678", width=1.1, dash="dot"), hovertemplate="%{y:.2f}<extra>seuil</extra>"),
                                  go.Scatter(x=dl_.index, y=dl_.values, name="Dollar large", line=dict(color=SERIE["dollar"], width=1.7), hovertemplate="%{y:.2f}<extra>dollar</extra>")],
                                 zone_mask=((Xp.dollar >= 0.995 * Xp.dollar_haut6m), "rgba(229,83,75,.18)")), width="stretch", config=CFG)
        q3, q4 = st.columns(2)
        # 3 · sensibilité
        with q3:
            se = Xp.sensibilite.dropna(); sv = L.sensibilite
            md(entete_q("3", "La sensibilité du marché au moteur", f"{nb(sv, 2)}", "warn" if sv < -0.2 else ("ok" if sv > 0.2 else "info"),
                        "corrélation 60 séances taux 10 ans / Nasdaq · négative = les taux pèsent sur le marché · positive = ils montent ensemble"))
            st.plotly_chart(mfig([go.Scatter(x=se.index, y=se.values, name="Sensibilité", line=dict(color=SERIE["ndx"], width=1.6), fill="tozeroy", fillcolor="rgba(192,138,216,.08)", hovertemplate="%{y:.2f}<extra>corrélation</extra>")],
                                 ref=[(0, "", "#3a4558")], rng=[-1, 1]), width="stretch", config=CFG)
        # 4 · pourquoi : l'inflation
        with q4:
            inf_ = Xp.inflation.dropna(); iv = L.inflation
            md(entete_q("4", "Pourquoi le moteur bouge · inflation", f"{nb(iv, 1)} %", "warn" if iv > 2 else "ok",
                        ("au-dessus de 2 % : une hausse des taux fait souvent baisser les actions" if iv > 2 else "sous 2 % : taux et actions montent ensemble") + " · feu actions à 3 %"))
            st.plotly_chart(mfig([go.Scatter(x=inf_.index, y=inf_.values, name="Inflation", line=dict(color=SERIE["inflation"], width=1.7, shape="hv"), hovertemplate="%{y:.1f} %<extra>inflation</extra>")],
                                 ref=[(2, "2 % · lien taux-actions", "#8a93a5"), (3, "3 % · feu actions", COUL["warn"])], suffix=" %"), width="stretch", config=CFG)
        q5, q6 = st.columns(2)
        # 5 · dégradation : VIX et reflux
        with q5:
            vx_, pic_ = Xp.vix.dropna(), Xp.vix_pic20.dropna(); refl = bool(L.vix_pic20 >= 30 and L.vix <= 0.85 * L.vix_pic20)
            md(entete_q("5", "Le décor se dégrade-t-il · VIX", f"{nb(L.vix, 1)}", "bad" if L.vix > 30 else ("ok" if refl else "info"),
                        "au-dessus de 30 : panique, entrer seulement au reflux (sous 85 % du pic)" + (" · REFLUX EN COURS" if refl else "")))
            st.plotly_chart(mfig([go.Scatter(x=(pic_ * 0.85).index, y=(pic_ * 0.85).values, name="85 % du pic 20 s.", line=dict(color="#5d6678", width=1, dash="dot"), hovertemplate="%{y:.1f}<extra>reflux</extra>"),
                                  go.Scatter(x=vx_.index, y=vx_.values, name="VIX", line=dict(color=SERIE["vix"], width=1.6), hovertemplate="%{y:.1f}<extra>VIX</extra>")],
                                 ref=[(30, "panique 30", COUL["bad"])], zones_=[(30, 200, "rgba(229,83,75,.07)")], rng=[max(0, vx_.min() - 3), max(vx_.max(), 32) + 3]), width="stretch", config=CFG)
        # pétrole : frein principal
        with q6:
            br_ = Xp.brent.dropna()
            if len(br_) > 25:
                b20 = br_.iloc[-1] / br_.iloc[-21] - 1; m200b = XL.brent.dropna().iloc[-200:].mean()
                md(entete_q("", "Le frein · pétrole (Brent)", f"{nb(br_.iloc[-1], 1)} $", "warn" if b20 > 0.10 else "info", f"20 séances {pc(b20)} · moyenne 200 {nb(m200b, 1)} $ · un pétrole qui monte freine l’exposition"))
                m2 = XL.brent.rolling(200).mean().reindex(br_.index)
                st.plotly_chart(mfig([go.Scatter(x=m2.index, y=m2.values, name="Moyenne 200", line=dict(color="#5d6678", width=1, dash="dot")),
                                      go.Scatter(x=br_.index, y=br_.values, name="Brent", line=dict(color=SERIE["brent"], width=1.6), hovertemplate="%{y:.1f} $<extra>Brent</extra>")]), width="stretch", config=CFG)
        # ---- historique des feux sur le Nasdaq
        fxn = FX.get("NDX")
        if fxn is not None:
            md(section("Les feux dans le temps · Nasdaq 100", "fond vert = taille pleine · ambre = moitié · sans fond = rien"))
            F_ = fxn["F"].iloc[-PM[per]:]; s_ = D["NDX"].loc[:asof].reindex(F_.index)
            fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.74, 0.26], vertical_spacing=0.05)
            zones(fig, F_["n"] >= 3, "rgba(63,185,127,.09)", 1); zones(fig, F_["n"] == 2, "rgba(227,165,59,.16)", 1)
            fig.add_trace(go.Scatter(x=s_.index, y=s_.values, name="Nasdaq 100", line=dict(color=SERIE["cours"], width=1.5), hovertemplate="%{y:,.0f}<extra>NDX</extra>"), 1, 1)
            fig.add_trace(go.Scatter(x=F_.index, y=F_["n"], name="Feux verts", line=dict(color=SERIE["pf"], width=1.4, shape="hv"), fill="tozeroy", fillcolor="rgba(110,155,245,.10)", hovertemplate="%{y:.0f}/4<extra>feux</extra>"), 2, 1)
            fig.update_layout(height=380, margin=dict(l=4, r=44, t=8, b=4), showlegend=False, **LAYOUT); axes(fig); fig.update_yaxes(range=[0, 4.3], dtick=1, row=2, col=1)
            st.plotly_chart(fig, width="stretch", config=CFG)
        # ---- autres lectures de l'outil (inchangées)
        md(section("Autres lectures de l’outil", "contexte, sans pouvoir de décision depuis la v7.0"))
        try:
            XM = series_macro(); lm = XM.iloc[-1]
            cards = [("Coût du capital", "ACTIF" if lm.interrupteur else ("ARMÉ" if lm.arme else "ÉTEINT"), "bad" if lm.interrupteur else ("warn" if lm.arme else "ok"),
                      f"10 ans {'+' if lm.taux10_6m >= 0 else ''}{nb(lm.taux10_6m)} pt / 6 mois · Fed {'+' if lm.fed_12m >= 0 else ''}{nb(lm.fed_12m)} pt / 12 mois"),
                     ("Taux réel · 12 mois", f"{'+' if lm.taux_reel_12m >= 0 else ''}{nb(lm.taux_reel_12m)} pt", "warn" if lm.taux_reel_12m >= SEUIL["taux_reel_12m"] else "ok", "vent contraire au-delà de +0,5 pt"),
                     ("Crédit sur marge", pc(lm.get("marge_yoy", np.nan)) if lm.get("marge_yoy", np.nan) == lm.get("marge_yoy", np.nan) else "—", "warn" if lm.get("alerte_marge", False) else "ok",
                      f"recul {lm.get('marge_recul', np.nan) * 100:.0f} pts du plus haut 6 mois" if lm.get("marge_recul", np.nan) == lm.get("marge_recul", np.nan) else ""),
                     inst_13f(),
                     ("Concentration · NDX", pc(lm.get("concentration", np.nan)) if lm.get("concentration", np.nan) == lm.get("concentration", np.nan) else "—", "warn" if C.get("concentration_60") else "ok", "alerte : ≥ +5 pts sur 60 séances")]
            md(strip(cards))
            Xm = XM.iloc[-PM[per]:]
            with st.expander("Graphiques : coût du capital, taux réel, crédit sur marge, concentration"):
                a1, a2 = st.columns(2)
                with a1:
                    md('<div class="lab" style="margin-top:6px">Coût du capital · variations (armé à +1 pt)</div>')
                    st.plotly_chart(mfig([go.Scatter(x=Xm.index, y=Xm.taux10_6m, name="10 ans · 6 mois", line=dict(color=SERIE["taux"], width=1.5)),
                                          go.Scatter(x=Xm.index, y=Xm.fed_12m, name="Fed · 12 mois", line=dict(color=SERIE["inflation"], width=1.3, dash="dash"))], ref=[(1.0, "+1 pt", COUL["bad"])]), width="stretch", config=CFG)
                with a2:
                    md('<div class="lab" style="margin-top:6px">Taux réel 10 ans · variation sur 12 mois</div>')
                    st.plotly_chart(mfig([go.Scatter(x=Xm.index, y=Xm.taux_reel_12m, name="Taux réel · 12 mois", line=dict(color=SERIE["reel"], width=1.5))], ref=[(SEUIL["taux_reel_12m"], "+0,5 pt", COUL["warn"])]), width="stretch", config=CFG)
                a3, a4 = st.columns(2)
                if "marge_yoy" in Xm and Xm.marge_yoy.notna().any():
                    with a3:
                        md('<div class="lab" style="margin-top:6px">Crédit sur marge (FINRA) · 12 mois et recul du plus haut 6 mois</div>')
                        st.plotly_chart(mfig([go.Scatter(x=Xm.index, y=Xm.marge_yoy * 100, name="Crédit · 12 mois (%)", line=dict(color="#d77fb0", width=1.5)),
                                              go.Scatter(x=Xm.index, y=Xm.marge_recul * 100, name="Recul (pts)", line=dict(color=SERIE["ndx"], width=1.2, dash="dash"))],
                                             ref=[(20, "20", COUL["warn"]), (40, "40", COUL["bad"])]), width="stretch", config=CFG)
                if "concentration" in Xm and Xm.concentration.notna().any():
                    with a4:
                        md('<div class="lab" style="margin-top:6px">Concentration · NDX contre ses membres à parts égales, 6 mois</div>')
                        st.plotly_chart(mfig([go.Scatter(x=Xm.index, y=Xm.concentration * 100, name="Concentration (pts)", line=dict(color="#4fbf9a", width=1.5))], ref=[(5, "+5 pts", COUL["warn"])]), width="stretch", config=CFG)
        except Exception as ex: st.caption(f"Autres lectures indisponibles : {ex}")
        with st.expander("Ma méthode de lecture, pas à pas"):
            md('<div class="txt"><b>1 · Quel est le moteur du régime ?</b> Souvent les taux, parfois le dollar ou le pétrole ; le VIX sert de suivi. Les taux créent la tension, le dollar la confirme.<br>'
               '<b>2 · Où est-il par rapport à ses seuils ?</b> Le seuil le plus fiable est celui du dollar : le plus haut des derniers mini-cycles. Franchi, les baisses qui suivent sont plus profondes (1995-2026). Pour les taux, le franchissement d’un seuil n’annonce rien en soi.<br>'
               '<b>3 · Quelle est la sensibilité du marché au moteur ?</b> Le lien change de sens selon le régime : les taux hauts pèsent sur les actions depuis 2011, pas toujours avant.<br>'
               '<b>4 · Pourquoi le moteur bouge-t-il ?</b> Inflation basse : taux et cours montent ensemble. Au-dessus de 2 % : une hausse des taux fait souvent baisser les actions. En correction, les taux baissent avec les actions (fuite vers les obligations) : ce n’est pas un danger de plus.<br>'
               '<b>5 · Le décor se dégrade-t-il ?</b> Surtout par le franchissement du seuil du dollar. Sans franchissement, le système a de l’inertie.<br>'
               'Ensuite, le prix confirme : retest d’une EMA tenu pour entrer, cassure d’un support pour sortir. Sortie sur la moyenne 200 : attendre jusqu’à la 3e séance dessous, sortir si le prix passe à plus de 2 ATR sous elle en moins de 3 séances. '
               'Règle n° 1 : ne jamais perdre d’argent ; règle n° 2 : ne jamais oublier la règle n° 1.</div>')

# ================================================================ MARCHÉS
def graphique(e, nj):
    s = e["s"].iloc[-nj:]; vix = C["vix_serie"].reindex(s.index).ffill(); q80 = C["q80_serie"].reindex(s.index).ffill()
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.74, 0.26], vertical_spacing=0.04)
    fut = pd.bdate_range(s.index[-1], periods=21); Q = cone(e)          # quantiles 10/25/50/75/90 à 0…20 séances
    for (a, b), al, lab in [((0, 4), 0.12, "Carte des prix 80 %"), ((1, 3), 0.22, "Carte des prix 50 %")]:
        fig.add_trace(go.Scatter(x=list(fut) + list(fut[::-1]), y=list(Q[:, b]) + list(Q[::-1, a]), fill="toself", fillcolor=f"rgba(110,155,245,{al})",
                                 line=dict(width=0), name=lab, hoverinfo="skip"), 1, 1)
    fig.add_trace(go.Scatter(x=fut, y=Q[:, 2], mode="lines", line=dict(color="#9fb6f7", width=1.3, dash="dot"), name="Médiane attendue",
                             hovertemplate="médiane %{y:,.0f}<extra></extra>"), 1, 1)
    for hh in (5, 10, 20):
        fig.add_trace(go.Scatter(x=[fut[hh], fut[hh]], y=[Q[hh, 0], Q[hh, 4]], mode="lines+markers", line=dict(color="#9fb6f7", width=1, dash="dot"), marker=dict(size=4, color="#9fb6f7"),
                                 showlegend=False, hovertemplate=f"Dans {hh} séances : 80 % de chances entre {nb(Q[hh, 0])} et {nb(Q[hh, 4])} (médiane {nb(Q[hh, 2])})<extra></extra>"), 1, 1)
    for k in (0, 2, 4):
        fig.add_annotation(x=fut[-1], y=Q[-1, k], text=f"<b>{nb(Q[-1, k], 0)}</b>", showarrow=False, xanchor="left", font=dict(color="#9fb6f7", size=10, family="JetBrains Mono"), row=1, col=1)
    fig.add_trace(go.Scatter(x=s.index, y=s.values, name="Cours", line=dict(color=SERIE["cours"], width=1.7), hovertemplate="%{y:,.2f}<extra>Cours</extra>"), 1, 1)
    for nom_sig, col, sym, lab in [("S5", COUL["ok"], "triangle-up", "Creux S5"), ("P4", COUL["warn"], "triangle-down", "Pic P4"), ("S7", COUL["info"], "star", "Creux de cycle S7")]:
        sg = e["series"][nom_sig].reindex(s.index).fillna(False).astype(bool); sg = sg & ~sg.shift(1, fill_value=False)
        if sg.any(): fig.add_trace(go.Scatter(x=s.index[sg], y=s[sg] * (0.985 if nom_sig != "P4" else 1.015), mode="markers", name=lab,
                                              marker=dict(color=col, size=8, symbol=sym, line=dict(color="#070b13", width=1)), hovertemplate=f"{lab}<extra></extra>"), 1, 1)
    m = e["mini"]
    niv = [("Sortie du cycle (A)", e["A"]["niveau_sortie"], COUL["bad"]), ("Couteau S5", e["S5"]["invalidation"] if e["S5"]["valide"] else None, "#f08a84"),
           ("Non-retour", m["niveau_non_retour"], COUL["warn"]), ("Fin de correction", m["niveau_confirmation"], COUL["ok"]),
           ("Bascule en correction", m["niveau_bascule"], COUL["warn"])]
    EQ = equiv_or(D, s.index[-1], {l_: y_ for l_, y_, _ in niv}) if e["nom"] == GDXN else None     # équivalent or des niveaux de GDX
    prev = None
    for lab, y, col in sorted([x for x in niv if x[1] is not None], key=lambda x: x[1]):
        proche = prev is not None and abs(y / prev - 1) < 0.03          # deux niveaux voisins : on décale l'étiquette
        fig.add_shape(type="line", x0=s.index[0], x1=fut[-1], y0=y, y1=y, line=dict(color=col, width=1.1, dash="dash"), row=1, col=1)
        fig.add_annotation(x=s.index[0] if not proche else s.index[len(s) // 3], y=y, text=f"{lab} · {nb(y)}" + (f" · or ≈ {nb(EQ['niveaux'][lab][1], 0)}" if EQ and lab in EQ["niveaux"] else ""), showarrow=False, xanchor="left",
                           yanchor="bottom" if not proche else "top", font=dict(color=col, size=10), bgcolor="rgba(7,11,19,.8)", borderpad=2, row=1, col=1)
        prev = y
    fig.add_trace(go.Scatter(x=q80.index, y=q80.values, name="Seuil de peur (80e)", line=dict(color="#5d6678", width=1.2, dash="dot"), hovertemplate="%{y:.1f}<extra>seuil</extra>"), 2, 1)
    fig.add_trace(go.Scatter(x=vix.index, y=np.maximum(vix.values, q80.values), fill="tonexty", fillcolor="rgba(229,83,75,.20)", line=dict(width=0), showlegend=False, hoverinfo="skip"), 2, 1)
    fig.add_trace(go.Scatter(x=vix.index, y=vix.values, name="VIX", line=dict(color=SERIE["vix"], width=1.5), hovertemplate="%{y:.1f}<extra>VIX</extra>"), 2, 1)
    E8 = [d for d in C["e80_dates"] if d >= s.index[0]]
    if E8: fig.add_trace(go.Scatter(x=E8, y=vix.reindex(E8).values, mode="markers", name="VIX entre dans la peur", marker=dict(color="#d77fb0", size=8, symbol="diamond")), 2, 1)
    fig.update_layout(height=600, margin=dict(l=4, r=56, t=30, b=6), **LAYOUT); axes(fig)
    fig.update_yaxes(title_text="VIX", row=2, col=1, title_font=dict(size=10))
    return fig

def carte_loi(l):
    j = l["jauge"]; b = ""
    if j is not None and j[1]:
        bd = (j[3][0] / j[1], j[3][1] / j[1]) if len(j) > 3 and j[3] is not None else None
        b = bar(j[0] / j[1], l["niveau"], (j[2] / j[1]) if j[2] is not None else None, bd)
    c = COUL[l["niveau"]]
    return carte(f'<div class="row"><span class="lab">{l["titre"]}</span><span style="color:{c};font-size:12px">{SYMB[l["niveau"]]}</span></div>'
                 f'<div class="mid num" style="margin-top:6px;color:{c}">{l["valeur"]}</div>{b}'
                 f'<div class="txt" style="margin-top:10px;font-size:12.5px">{l["conclusion"]}</div><div class="small" style="margin-top:8px;color:{INK["mute"]}">{l["source"]}</div>', "card law", f"border-left-color:{c}")

def tuiles_marche(e, repere=False):
    m = e["mini"]
    A = e["A"]; dA = A["niveau_sortie"] / e["prix"] - 1 if A["investie"] else None
    if m["phase"] == "correction": mv, mn_, md_ = f"CORRECTION {pc(-m['ampleur'])}", "warn", f"séance {m['seances']} · au pire {pc(-m['ampleur_max'])} ({nb(m['x_seuil_max'])} seuil)"
    else: mv, mn_, md_ = f"HAUSSE {pc(m['ampleur'])}", ("warn" if m["retombee"] / e["seuil_mini"] >= 0.5 else "ok"), f"{m['seances']} séances · {pc(-m['retombee'])} depuis son plus haut"
    lo10, hi10 = e["bande80"][10]
    tiles = [("Cycle", "OUVERT" if A["investie"] else "FERMÉ", "ok" if A["investie"] else "bad", f"J+{e['cycle']['seances']} · sortie à {nb(A['niveau_sortie'])} ({pc(dA)})" if A["investie"] else f"dernier S7 {jour(e['dernier_S7'])}"),
             ("Mini-cycle", mv, mn_, md_),
             ("Signal de creux S5", "ACTIF" if e["S5"]["valide"] else "—", "ok" if e["S5"]["valide"] else "mute", f"couteau sous {nb(e['S5']['invalidation'])}" if e["S5"]["valide"] else f"dernier le {jour(e['S5']['dernier'])}"),
             ("Carte des prix · 10 séances", f"{nb(lo10, 0)} – {nb(hi10, 0)}", "info", f"80 % · bas {pc(lo10 / e['prix'] - 1, 0)} / haut {pc(hi10 / e['prix'] - 1, 0)}")]
    if repere: tiles = [(l_, v_, "info" if n_ in ("ok", "bad") else n_, d_) for l_, v_, n_, d_ in tiles[1:]]      # GDX : pas de cycle A, couleurs neutres
    md(strip(tiles))

def bloc_regime_petrole():
    R_ = regime_petrole()
    if not R_: return
    md(section("Régime du pétrole · accélération des prix", "repère, pas un signal"))
    t = [("Cycle du Brent", "ACCÉLÉRATION" if R_["on"] else "PAS D’ACCÉLÉRATION", "ok" if R_["on"] else "mute",
          f"vitesse 20 s. centile {R_['cbv']:.0%} · écart à la moyenne 200 centile {R_['cbm']:.0%}"),
         ("Vitesse du Brent · 20 séances", f"{'+' if R_['bv'] >= 0 else ''}{nb(R_['bv'], 2)} σ", "info", "monte au premier tiers d’un cycle puis se maintient"),
         ("Mini-hausse de XLE", f"centile {R_['cxv']:.0%}", "ok" if R_["cxv"] >= 0.7 else "mute", f"vitesse 20 s. de XLE {'+' if R_['xv'] >= 0 else ''}{nb(R_['xv'], 2)} σ (AUC 0,70-0,74)")]
    md(strip(t))
    st.caption("Le pétrole reste non timable (petrole_2022) : ce repère dit si l’on est probablement dans un cycle, pas quand entrer ni sortir. Le cycle se confirme par son catalyseur (dossier pétrole). Poche pétrole (ton arbitrage, 25 % du capital au plus si le cash est disponible) : voir l’onglet Décisions.")

def vue_marche(n):
    e = E[n]; vtxt, vniv, raison = V[n]; s = e["s"]; ch1 = s.iloc[-1] / s.iloc[-2] - 1
    dl = delta(f"{d2} : {V2[n][0].lower()} · cours {nb(E2[n]['prix'])} ({pc(e['prix'] / E2[n]['prix'] - 1)})") if R2 and n in E2 else ""
    fx = FX.get(n); fh = (f'<div class="small" style="margin-top:8px">{feux_html([(a, bool(v)) for a, v in fx["F"].iloc[-1].drop("n").items()], 8)}<span style="margin-left:8px">feux {int(fx["n"])}/4 · taille conseillée ×{fk(LEC.brideur(fx["n"]))}</span></div>'
                          if fx and fx["n"] == fx["n"] and n not in ("Pétrolières (XLE)",) else "")
    md(f'<div class="card" style="display:flex;justify-content:space-between;gap:20px;flex-wrap:wrap;align-items:center;margin-top:10px">'
       f'<div><div class="lab">{n} · seuils cycle {pc(e["seuil_cycle"], 1, False)} · mini {pc(e["seuil_mini"], 1, False)}</div><div class="row" style="justify-content:flex-start;gap:12px;margin-top:6px">'
       f'<span style="font-size:20px;font-weight:600;color:{INK["hi"]}">{COURT[n]}</span><span class="num" style="font-size:22px;color:{INK["hi"]}">{nb(e["prix"])}</span>{chip(pc(ch1), "ok" if ch1 >= 0 else "bad")}</div>{dl}</div>'
       f'<div style="max-width:640px"><div class="row" style="justify-content:flex-start;gap:10px">{badge(vtxt, vniv, True)}<span class="small">position selon la règle (cycle A + mini-cycle)</span></div>'
       f'<div class="txt" style="margin-top:8px">{raison}</div>{fh}</div></div>')
    md('<div style="height:10px"></div>')
    tuiles_marche(e)
    per = st.segmented_control("Période", ["3 mois", "6 mois", "1 an", "3 ans", "10 ans"], default="1 an", label_visibility="collapsed", key="per_" + n) or "1 an"
    st.plotly_chart(graphique(e, {"3 mois": 63, "6 mois": 126, "1 an": 252, "3 ans": 756, "10 ans": 2520}[per]), width="stretch", config=CFG)
    q20 = cone(e, [20])[0]; an = e["analogue"]
    md(f'<div class="small">Carte des prix : ce qu’ont fait les {an["n"]} situations les plus proches (6 marchés, {mem_txt} ; même {an["critere"]}), ramenées à la volatilité du jour. '
       f'Médiane à 20 séances {pc(q20[2] / e["prix"] - 1)} ; 80 % entre {pc(q20[0] / e["prix"] - 1)} et {pc(q20[4] / e["prix"] - 1)}. Un cône qui penche vers le bas = les cas comparables ont plus souvent prolongé la baisse.</div>')
    md(section("Lecture par nos lois", "une lecture, pas une règle"))
    lois = LO[n]
    for i in range(0, len(lois), 3):
        for col, l in zip(st.columns(3), lois[i:i + 3]):
            with col: md(carte_loi(l))
        md('<div style="height:8px"></div>')
    if n in THEMES: bloc_titres(n)

def bloc_titres(n):
    md(section(f"Titres de la thématique · {THEMES[n]}"))
    t = TI.get(n)
    if not t or not t.get("dispo"):
        st.info("Sélection des titres indisponible : " + (t["raison"] if t else TI.get("erreur", "cours des titres non chargés"))); return
    c1, c2 = st.columns([1, 2.6])
    with c1: md(carte(f'<div class="lab">Position en titres</div><div style="margin:10px 0">{badge(t["etat"], t["niveau"], True)}</div>'
                      f'<div class="txt">{t["texte"]}</div><div class="small" style="margin-top:10px">Cœur : <b style="color:{INK["hi"]}">{" · ".join(t["coeur"])}</b></div>'
                      f'<div class="small">Liste figée au S5 du {jour(t["date_liste"])}</div>'))
    cpc = lambda x: COUL["ok"] if x >= 0 else COUL["bad"]
    rows = [[f'<span class="t">{l["titre"]}</span>', chip("CŒUR", "ok") if l["coeur"] else chip("LISTE", "mute"), f'<span class="num">{nb(l["beta"], 2)}</span>', f'<span class="num">{nb(l["cours"])}</span>',
             f'<span class="num" style="color:{cpc(l["depuis"])}">{pc(l["depuis"])}</span>', f'<span class="num" style="color:{cpc(l["r20"])}">{pc(l["r20"])}</span>', f'<span class="num">{pc(l["recul"])}</span>',
             f'<span style="color:{COUL["ok"] if l["ma50"] else COUL["bad"]}">{"▲ dessus" if l["ma50"] else "▼ dessous"}</span>'] for l in t["lignes"]]
    with c2: md(carte(table([("Titre", "l"), ("Rôle", "l"), ("Bêta", "r"), ("Cours", "r"), ("Depuis S5", "r"), ("20 s.", "r"), ("vs haut 1 an", "r"), ("MM50", "c")], rows, 620)
                      + f'<div class="small" style="margin-top:10px">Parmi les 15 plus gros {"volumes" if n == "NDX" else "poids"} ({t["source"]}), les 5 qui ont le plus amplifié les mini-corrections de l’indice sur 2 ans (bêta en correction). '
                      f'Cœur = les 2 premiers{" (hors titres déjà au cœur des semis)" if n == "NDX" else ""}. Gain du cœur : il tient à quelques grands rebonds, la médiane par trade vaut l’indice (coeur_controles).</div>', "card", "padding:6px 10px 12px"))

def vue_or():
    if O is None: st.warning("Données des mines indisponibles."); return
    nd, na = sum(O["decor"].values()), sum(O["amorce"].values()); b = O["budget"]
    etat = ("INVESTIE", "ok") if O["investie"] else (("DÉCOR PRÊT", "warn") if nd == 3 else ("EN ATTENTE", "mute"))
    c1, c2, c3 = st.columns([1.4, 1, 1])
    manque = f"Ordre : ne rien acheter. Il manque {3 - nd} condition{'s' if 3 - nd > 1 else ''} de décor et {3 - na} d’amorce. Achat à la clôture du jour où les six sont vertes, sans attendre ni anticiper."
    with c1: md(carte(f'<div class="lab">Stratégie or · mines (cœur de 2) + PHYS</div><div style="margin:10px 0">{badge(etat[0], etat[1], True)}</div>'
                      f'<div class="txt">{"Ordre : tenir. Vendre à la clôture du jour où l’une des trois sorties ci-dessous est franchie." if O["investie"] else ("Ordre : ne rien acheter tant que l’amorce n’est pas à 3/3 ; acheter à la clôture du jour où elle l’est." if nd == 3 else manque)}</div>'
                      f'<div class="row" style="margin-top:12px"><span class="small">Or <b class="num" style="color:{INK["hi"]}">{nb(O["or_prix"], 1)}</b></span><span class="small">GDX <b class="num" style="color:{INK["hi"]}">{nb(O["gdx"])}</b></span><span class="small">GVZ <b class="num" style="color:{INK["hi"]}">{nb(O["gvz"], 1)}</b></span></div>'
                      + (delta(f"{d2} : décor {sum(O2['decor'].values())}/3, amorce {sum(O2['amorce'].values())}/3, budget {O2['budget']['part']:.0%}") if R2 and O2 else "")))
    with c2: md(carte(f'<div class="lab">Conditions remplies</div><div class="row" style="margin-top:8px;justify-content:space-around"><div class="counter"><div class="num" style="font-size:38px;font-weight:600;color:{COUL["ok"] if nd == 3 else INK["hi"]}">{nd}<span style="font-size:18px;color:{INK["mute"]}">/3</span></div><div class="small">décor</div></div>'
                      f'<div class="counter"><div class="num" style="font-size:38px;font-weight:600;color:{COUL["ok"] if na == 3 else INK["hi"]}">{na}<span style="font-size:18px;color:{INK["mute"]}">/3</span></div><div class="small">amorce</div></div></div>'))
    bt = (f"GDX en correction {pc(b['profondeur'])}, séance {b['seances']} / ≈ {b['duree']:.0f}. 90 % de mines seulement après −17 % et la durée dépassée." if b["phase"] == "correction"
          else f"GDX en hausse, {b['seances']} séances / ≈ {b['duree']:.0f}, écart à l'or {pc(b['ecart'])}. 50 % de mines en surchauffe (écart ≥ +20 % et durée dépassée).")
    with c3: md(carte(f'<div class="lab">Budget de risque · part de mines, le reste en PHYS</div><div class="row"><span class="big num" style="font-size:34px">{b["part"]:.0%}</span>{jauge(b["part"], 1, "info", 0.7, 100)}</div><div class="small">{bt}</div>'))
    md(section("1 · Décision · les six conditions d’entrée"))
    def cond(lab, ok_, val, frac, rep, aide):
        c = COUL["ok"] if ok_ else "#3a4558"
        return carte(f'<div class="row"><span class="lab">{lab}</span><span style="color:{c};font-size:14px">{"✔" if ok_ else "○"}</span></div>'
                     f'<div class="mid num" style="margin-top:4px;color:{COUL["ok"] if ok_ else INK["hi"]}">{val}</div>{bar(frac, "ok" if ok_ else "mute", rep)}<div class="small" style="margin-top:8px">{aide}</div>', "card law", f"border-left-color:{c}")
    vr = O["var20"]
    r1 = [("Dollar fort", O["decor"]["dollar"], f"rang {nb(O['dollar_rang'], 0)}/100", O["dollar_rang"] / 100, 0.9, "rang ≥ 90 sur 1 an, dans les 60 dernières séances"),
          ("Taux réel haut", O["decor"]["taux"], f"rang {nb(O['taux_reel_rang'], 0)}/100", O["taux_reel_rang"] / 100, 0.9, "rang ≥ 90 sur 1 an, dans les 60 dernières séances"),
          ("Spéculateurs vendus", O["decor"]["spec"], f"rang {nb(O['spec_rang'], 0)}/100", 1 - O["spec_rang"] / 100, 0.9, "rang ≤ 10 sur 3 ans (CFTC) : barre pleine = spéculateurs au plus bas")]
    r2 = [("Taux réel qui baisse", O["amorce"]["taux"], f"{'+' if vr['taux'] >= 0 else ''}{nb(vr['taux'])} pt", 0.5 + np.clip(-vr["taux"], -0.5, 0.5), 0.5, "variation sur 20 séances < 0 (barre à droite du repère)"),
          ("Volatilité de l'or qui baisse", O["amorce"]["vol"], f"{'+' if vr['vol'] >= 0 else ''}{nb(vr['vol'], 1)} pt", 0.5 + np.clip(-vr["vol"] / 10, -0.5, 0.5), 0.5, "GVZ sur 20 séances < 0"),
          ("Mines meilleures que le S&P", O["amorce"]["gdx_sp"], pc(np.expm1(vr["gdx_sp"])), 0.5 + np.clip(vr["gdx_sp"] * 2.5, -0.5, 0.5), 0.5, "écart GDX − S&P sur 20 séances > 0")]
    for row in (r1, r2):
        for col, x in zip(st.columns(3), row):
            with col: md(cond(*x))
        md('<div style="height:8px"></div>')
    g_ = E.get("Mines d'or (GDX)")
    if g_:
        md(section("2 · Lecture du marché des mines (GDX)", "le S5 et le P4 de GDX ne donnent pas d’ordre (écartés le 17/11)"))
        md('<div class="small" style="margin-bottom:8px">Mini-cycle, S5 or (repère, ne pas trader dessus) et carte des prix, calculés sur l’ETF GDX, que tu ne trades pas. Les ordres viennent du point 1 seulement : ne jamais acheter ni vendre l’or sur ces repères.</div>')
        tuiles_marche(g_, repere=True)
        pg = st.segmented_control("Période GDX", ["3 mois", "6 mois", "1 an", "3 ans", "10 ans"], default="1 an", label_visibility="collapsed", key="per_gdx_rep") or "1 an"
        st.plotly_chart(graphique(g_, {"3 mois": 63, "6 mois": 126, "1 an": 252, "3 ans": 756, "10 ans": 2520}[pg]), width="stretch", config=CFG)
        m_ = g_["mini"]; EQ = equiv_or(D, g_["date"], {"Fin de correction": m_["niveau_confirmation"], "Non-retour": m_["niveau_non_retour"],
                                                     "Sortie du cycle (A)": g_["A"]["niveau_sortie"], "Bascule en correction": m_["niveau_bascule"]})
        if EQ and EQ["niveaux"]:
            rows = [[k, f'<span class="num">{nb(v)}</span>', f'<span class="num">{pc(v / EQ["gdx"] - 1)}</span>', f'<span class="num">{nb(o, 0)} $</span>', f'<span class="num">{pc(o / EQ["or_"] - 1)}</span>']
                    for k, (v, o) in sorted(EQ["niveaux"].items(), key=lambda x: -x[1][0])]
            md(carte(f'<div class="lab" style="padding:6px 4px">Niveaux de GDX et équivalent or · GDX {nb(EQ["gdx"])} · or {nb(EQ["or_"], 0)} $ · sensibilité β {nb(EQ["beta"])} (250 séances)</div>'
                     + table([("Niveau", "l"), ("GDX", "r"), ("Écart", "r"), ("Or ≈", "r"), ("Écart", "r")], rows)
                     + f'<div class="small" style="margin-top:6px;padding:0 4px 6px">Or ≈ or du jour × (niveau / GDX)^(1/β). Lecture, pas une règle : en krach de liquidité les mines baissent 4 à 10 fois plus que l’or, et le niveau GDX peut tomber sans que l’or atteigne son équivalent.</div>', "card", "padding:6px 8px"))
            md('<div class="lab" style="margin:14px 0 4px">Cours de l’or avec les niveaux de GDX convertis en or</div>')
            og = D["or"].loc[:g_["date"]].dropna().iloc[-{"3 mois": 63, "6 mois": 126, "1 an": 252, "3 ans": 756, "10 ans": 2520}[pg]:]
            fo = go.Figure(go.Scatter(x=og.index, y=og.values, name="Or", line=dict(color=SERIE["or_"], width=1.7), hovertemplate="%{y:,.0f} $<extra>Or</extra>"))
            CL = {"Fin de correction": COUL["ok"], "Non-retour": COUL["warn"], "Sortie du cycle (A)": COUL["bad"], "Bascule en correction": COUL["warn"]}
            prev = None
            for k, (v, o) in sorted(EQ["niveaux"].items(), key=lambda x: x[1][1]):
                proche = prev is not None and abs(o / prev - 1) < 0.02
                fo.add_hline(y=o, line=dict(color=CL.get(k, "#8a93a5"), width=1.1, dash="dash"))
                fo.add_annotation(x=og.index[0] if not proche else og.index[len(og) // 3], y=o, text=f"{k} · or ≈ {nb(o, 0)} $ (GDX {nb(v)})", showarrow=False, xanchor="left",
                                  yanchor="bottom" if not proche else "top", font=dict(color=CL.get(k, "#8a93a5"), size=10), bgcolor="rgba(7,11,19,.8)", borderpad=2)
                prev = o
            fo.update_layout(height=340, margin=dict(l=4, r=44, t=6, b=6), showlegend=False, **LAYOUT); axes(fo)
            lo_ = min([og.min()] + [o for _, o in EQ["niveaux"].values()]); hi_ = max([og.max()] + [o for _, o in EQ["niveaux"].values()])
            fo.update_yaxes(range=[lo_ * 0.97, hi_ * 1.03])
            st.plotly_chart(fo, width="stretch", config=CFG)
            md('<div class="small">Les niveaux sont ceux de GDX du jour, convertis avec la sensibilité β : ils bougent chaque jour avec GDX et l’or. Même période que le graphique GDX.</div>')
    md(section("3 · Signaux d’entrée de la stratégie or et volatilité de l’or"))
    per = st.segmented_control("Période or", ["1 an", "3 ans", "10 ans", "Tout"], default="3 ans", label_visibility="collapsed") or "3 ans"
    nj = {"1 an": 252, "3 ans": 756, "10 ans": 2520, "Tout": 10 ** 6}[per]
    g = O["mines"].iloc[-nj:]; pos = O["position"].reindex(g.index); vo = O["vol_or"].reindex(g.index)
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.72, 0.28], vertical_spacing=0.05); inn = pos.values > 0
    if inn.any(): fig.add_trace(go.Scatter(x=g.index, y=np.where(inn, g.values, np.nan), fill="tozeroy", fillcolor="rgba(63,185,127,.09)", line=dict(width=0), name="Stratégie investie", hoverinfo="skip"), 1, 1)
    fig.add_trace(go.Scatter(x=g.index, y=g.values, name="GDX", line=dict(color=SERIE["or_"], width=1.7), hovertemplate="%{y:,.2f}<extra>GDX</extra>"), 1, 1)
    sg = [d for d in O["signaux"] if d >= g.index[0]]
    if sg: fig.add_trace(go.Scatter(x=sg, y=g.reindex(sg).values * 0.97, mode="markers", name="Signal d'entrée", marker=dict(color=COUL["ok"], size=11, symbol="triangle-up", line=dict(color="#070b13", width=1.2))), 1, 1)
    fig.add_trace(go.Scatter(x=vo.index, y=vo.values, name="Volatilité de l'or (GVZ)", line=dict(color=SERIE["vix"], width=1.4)), 2, 1)
    fig.update_layout(height=500, margin=dict(l=4, r=44, t=30, b=6), **LAYOUT); axes(fig)
    fig.update_yaxes(range=[g.min() * 0.9, g.max() * 1.05], row=1, col=1)
    st.plotly_chart(fig, width="stretch", config=CFG)
    md(section("Sorties", "vendre à la clôture dès que l’une est franchie (une fois investi)"))
    nv = O["niveaux"] or {}
    sx = [("Stop de départ · GDX −10 %", nb(nv.get("stop_depart")) if nv.get("stop_depart") else "—", "mute", "tant que GDX n'a pas fait +10 % depuis l'entrée"),
          ("Recul de l'or · −13 %", nb(nv.get("or_moins13"), 1) if nv else "—", "mute", "depuis son plus haut depuis l'entrée"),
          ("Règle de cycle · or −15 % + macro", nb(nv.get("or_moins15"), 1) if nv else "—", "mute", f"et taux réel ou dollar en hausse sur 63 séances (aujourd'hui : {'oui' if O['macro'] else 'non'})")]
    md(strip(sx))
    OT = or_titres(O, D.get("titres"), asof, D.get("Mines d'or (GDX)", pd.Series(dtype=float)).loc[:asof], MARCHES["Mines d'or (GDX)"]["mini"])
    if OT:
        md(section("4 · Titres · liste des 5 mines et cœur de 2"))
        c1, c2 = st.columns([1, 2.6])
        with c1: md(carte(f'<div class="lab">Position en titres</div><div style="margin:10px 0">{badge(OT["etat"], OT["niveau"], True)}</div><div class="txt">{OT["texte"]}</div>'
                          f'<div class="small" style="margin-top:10px">Composition GDX au {OT["date_compo"]} (déclaration SEC). Part de mines = budget de risque, réparti sur les 2 mines ; le reste en PHYS (or_phys).</div>'))
        rows = [[f'<span class="t">{l["titre"]}</span>', chip("CŒUR", "ok") if l["coeur"] else chip("LISTE", "mute"), f'<span class="num">{nb(l["beta"], 2)}</span>', f'<span class="num">{nb(l["poids"], 1)} %</span>',
                 f'<span class="num">{nb(l["cours"])}</span>', f'<span class="num" style="color:{COUL["ok"] if l["r20"] >= 0 else COUL["bad"]}">{pc(l["r20"])}</span>', f'<span class="num">{pc(l["recul"])}</span>',
                 f'<span style="color:{COUL["ok"] if l["ma50"] else COUL["bad"]}">{"▲ dessus" if l["ma50"] else "▼ dessous"}</span>'] for l in OT["lignes"]]
        with c2: md(carte(table([("Titre", "l"), ("Rôle", "l"), ("Bêta", "r"), ("Poids GDX", "r"), ("Cours", "r"), ("20 s.", "r"), ("vs haut 1 an", "r"), ("MM50", "c")], rows, 640)
                          + '<div class="small" style="margin-top:10px">Choix du trader (17/11/2026) : parmi les 15 plus gros poids, les 5 qui amplifient le plus les mini-corrections de GDX ; cœur = les 2 premiers. Avec le budget mines / PHYS (or_phys, 18/11/2026) : 2022-2026 +40,6 %/an, pire baisse −28 % ; 2013-2026 +20,5 %/an, −36 % (100 % mines : −48 %). Cours en devise locale (.TO Toronto, .AX Sydney, .L Londres).</div>', "card", "padding:6px 10px 12px"))
    bloc_mp("Or", "or", "Mines d'or (GDX)", "5 · Matière première · or et rapport mines / or")

with t_mk:
    choix = [k for k in E if k != "Mines d'or (GDX)"] + ["Or"]
    n = st.segmented_control("Marché", choix, default="NDX" if "NDX" in E else choix[0], format_func=lambda x: COURT[x], label_visibility="collapsed") or "NDX"
    if n == "Or": vue_or()
    else:
        vue_marche(n)
        if n == "Pétrolières (XLE)": bloc_regime_petrole(); bloc_mp("Brent", "brent", n)

# ================================================================ HISTORIQUE (interroger l'historique)
with t_hist:
    md(section("Interroger l’historique", "un marché, un signal, une période : ce qui s’est passé ensuite, à chaque fois"))
    c1, c2, c3 = st.columns([2, 2, 2])
    mk = c1.multiselect("Marchés", list(E), default=["NDX"] if "NDX" in E else None, format_func=lambda x: COURT[x])
    sg = c2.multiselect("Signaux", sorted(H["signal"].unique()), default=["S5 mini"])
    an_ = c3.slider("Années", 1990, asof.year, (max(1990, asof.year - 4), asof.year))
    c4, c5 = st.columns(2)
    vixmin = c4.slider("VIX minimum le jour du signal", 0, 60, 0)
    retard = c5.toggle("Seulement avec un retard ≥ 3,3 pts sur le S&P (20 séances)")
    q = H[H["marché"].isin(mk or list(E)) & H["signal"].isin(sg or H["signal"].unique()) & H.date.dt.year.between(*an_)].copy()
    if vixmin: q = q[C["vix_serie"].reindex(q.date).values >= vixmin]
    if retard:
        rel = []
        for _, r in q.iterrows():
            s_ = E[r["marché"]]["s"]; spx = E[SP]["s"]; t = s_.index.get_loc(r.date)
            rel.append(np.nan if t < 20 else (s_.iloc[t] / s_.iloc[t - 20] - 1) - (spx.asof(r.date) / spx.asof(s_.index[t - 20]) - 1))
        q = q[np.array(rel) <= SEUIL["retard"]]
    if len(q):
        r20 = q["20 s."].dropna()
        md(strip([("Occurrences", str(len(q)), "info"), ("Gain moyen à 20 séances", pc(r20.mean()), "ok" if r20.mean() > 0 else "bad"),
                  ("Positifs à 20 séances", pc((r20 > 0).mean(), 0, False), "ok" if (r20 > 0).mean() > 0.5 else "warn"), ("Pire recul moyen (20 s.)", pc(q["pire 20 s."].mean()), "bad")]))
        g = q.groupby(["marché", "signal"])[["5 s.", "20 s.", "40 s."]].mean().reset_index()
        fig = go.Figure()
        for hz, col in [("5 s.", "#9fb6f7"), ("20 s.", "#6e9bf5"), ("40 s.", "#3d63c4")]:
            fig.add_trace(go.Bar(x=[f"{COURT[a]} · {b_}" for a, b_ in zip(g["marché"], g["signal"])], y=g[hz] * 100, name=f"à {hz}", marker_color=col, marker_line_width=0,
                                 text=[pc(x) for x in g[hz]], textposition="outside", textfont=dict(family="JetBrains Mono", size=10.5), hovertemplate="%{y:.1f} %<extra></extra>"))
        fig.update_layout(barmode="group", bargap=0.35, bargroupgap=0.08, height=360, margin=dict(l=4, r=44, t=30, b=6), **{k: v for k, v in LAYOUT.items() if k != "hovermode"})
        axes(fig); fig.update_xaxes(showspikes=False); fig.update_yaxes(ticksuffix=" %", zeroline=True, zerolinecolor="#2a3446")
        st.plotly_chart(fig, width="stretch", config=CFG)
        with st.expander(f"Voir les {len(q)} occurrences"):
            aff = q.copy(); aff["marché"] = aff["marché"].map(COURT); aff["date"] = aff.date.map(jour); aff["prix"] = aff.prix.map(nb)
            for col in ["5 s.", "20 s.", "40 s.", "pire 20 s."]: aff[col] = aff[col].map(pc)
            st.dataframe(aff, hide_index=True, width="stretch", height=380)
            st.download_button("Télécharger (CSV)", q.to_csv(index=False).encode("utf-8"), "signaux.csv", "text/csv")
    else: st.info("Aucun signal pour ces filtres.")
    md('<div class="small" style="margin-top:12px">Un filtre ajouté ici est une piste, pas une loi : il devient une règle après son protocole et sa validation hors échantillon.</div>')
