"""Système visuel de CyclesQuant : couleurs à sens fonctionnel, composants HTML/SVG compacts.
Aucune logique de calcul ici : ces fonctions ne font que présenter des valeurs déjà calculées."""
import numpy as np

# ---------------------------------------------------------------- couleurs (chaque couleur a un sens)
COUL = dict(ok="#3fb97f", warn="#e3a53b", bad="#e5534b", info="#6e9bf5", mute="#6b7385")
FOND = dict(ok="rgba(63,185,127,.10)", warn="rgba(227,165,59,.10)", bad="rgba(229,83,75,.11)", info="rgba(110,155,245,.10)", mute="rgba(107,115,133,.10)")
ICON = dict(ok="●", warn="▲", bad="■", info="◆", mute="○")
INK = dict(hi="#eef1f6", txt="#c9cfda", sec="#8a93a5", mute="#5d6678", line="#1a2232", line2="#232d40", surf="#0d1320", surf2="#111a2a", bg="#070b13")
SERIE = dict(pf="#6e9bf5", sp="#9aa3b2", ndx="#c08ad8", cours="#e6e9ef", m50="#6e9bf5", m200="#e3a53b", vix="#b58cf0", taux="#e98a4e", dollar="#5ec4d6",
             inflation="#e3a53b", reel="#5ec4d6", brent="#c9a45b", or_="#d9b54a")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');
:root { --bg:#070b13; --s1:#0d1320; --s2:#111a2a; --ln:#1a2232; --ln2:#232d40; --hi:#eef1f6; --tx:#c9cfda; --sec:#8a93a5; --mu:#5d6678;
        --ok:#3fb97f; --warn:#e3a53b; --bad:#e5534b; --info:#6e9bf5; }
html, body, [class*="css"], .stMarkdown, .stText, button, input { font-family: 'Inter', system-ui, sans-serif; }
.stApp { background: var(--bg); }
.block-container { padding-top: 1.1rem; padding-bottom: 3rem; max-width: 1360px; }
header[data-testid="stHeader"] { background: transparent; height: 0; }
section[data-testid="stSidebar"] { background: #0a0f1a; border-right: 1px solid var(--ln); }
section[data-testid="stSidebar"] .stCaption, section[data-testid="stSidebar"] p { font-size: 12.5px; }
.num { font-family: 'JetBrains Mono', ui-monospace, monospace; font-variant-numeric: tabular-nums; letter-spacing: -.01em; }
div[data-testid="stMarkdownContainer"] > div { line-height: 1.45; }

/* ---------- en-tête */
.cq-head { display:flex; justify-content:space-between; align-items:center; gap:16px; flex-wrap:wrap; padding: 2px 0 14px; border-bottom:1px solid var(--ln); margin-bottom: 14px; }
.cq-brand { display:flex; align-items:baseline; gap:14px; flex-wrap:wrap; }
.cq-logo { font-weight:700; font-size:15px; letter-spacing:.24em; color:var(--hi); }
.cq-logo b { color: var(--info); font-weight:700; }
.cq-date { font-size:13px; color:var(--sec); }
.cq-date .num { color:var(--hi); font-size:13px; }
.cq-status { display:flex; gap:6px; flex-wrap:wrap; }
.pill { display:inline-flex; align-items:center; gap:6px; padding:3px 10px; border-radius:999px; font-size:11.5px; font-weight:600; color:var(--sec); border:1px solid var(--ln2); white-space:nowrap; }
.pill i { width:6px; height:6px; border-radius:50%; display:inline-block; }

/* ---------- bandeau de synthèse */
.cq-strip { display:grid; grid-template-columns: repeat(5, minmax(0,1fr)); gap:1px; background:var(--ln); border:1px solid var(--ln); border-radius:10px; overflow:hidden; margin-bottom: 6px; }
.cq-strip > div { background: var(--s1); padding: 12px 14px 11px; min-width:0; }
.cq-k { font-size:10.5px; letter-spacing:.14em; text-transform:uppercase; color:var(--mu); font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.cq-v { font-size:21px; font-weight:600; color:var(--hi); margin-top:5px; line-height:1.15; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.cq-v.txtv { font-size:17px; letter-spacing:.02em; white-space:normal; line-height:1.25; margin-top:6px; }
.cq-d { font-size:11.5px; color:var(--sec); margin-top:3px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
@media (max-width: 900px) { .cq-strip { grid-template-columns: repeat(2, minmax(0,1fr)) !important; } .cq-strip > div:nth-child(odd):last-child { grid-column: span 2; } }

/* ---------- titres de section */
.sec { display:flex; align-items:baseline; justify-content:space-between; gap:12px; font-size:11px; letter-spacing:.18em; color:var(--sec); font-weight:600;
       margin: 26px 0 10px 0; text-transform: uppercase; padding-bottom:7px; border-bottom:1px solid var(--ln); }
.sec span { letter-spacing:0; text-transform:none; font-weight:400; color:var(--mu); font-size:12px; }
.lead { font-size:13.5px; color:var(--sec); margin:-2px 0 12px; max-width: 920px; }

/* ---------- surfaces */
.card { background:var(--s1); border:1px solid var(--ln); border-radius:10px; padding:14px 16px; height:100%; }
.card.tight { padding: 11px 13px; }
.card.flat { background:transparent; border:none; padding:0; }
.lab { font-size:10.5px; letter-spacing:.14em; text-transform:uppercase; color:var(--mu); font-weight:600; }
.big { font-size:26px; font-weight:600; color:var(--hi); line-height:1.15; }
.mid { font-size:17px; font-weight:600; color:var(--hi); }
.txt { font-size:13px; color:var(--tx); line-height:1.5; }
.small { font-size:11.5px; color:var(--sec); line-height:1.45; }
.row { display:flex; justify-content:space-between; align-items:center; gap:8px; }
.chip { display:inline-block; padding:2px 8px; border-radius:5px; font-size:11px; font-weight:600; letter-spacing:.03em; margin: 2px 4px 2px 0; white-space:nowrap; }
.badge { display:inline-block; padding:3px 9px; border-radius:5px; font-size:11px; font-weight:700; letter-spacing:.1em; white-space:nowrap; }
.badge.lg { font-size:13px; padding:6px 12px; }
.bar { height:5px; background:var(--ln2); border-radius:3px; position:relative; overflow:visible; margin-top:8px; }
.bar > i { position:absolute; left:0; top:0; bottom:0; border-radius:3px; }
.bar > b { position:absolute; top:-4px; width:2px; height:13px; background:#dfe4ec; border-radius:1px; }
.law { border-left: 3px solid; }
.counter { text-align:center; }
.kv { display:flex; justify-content:space-between; font-size:12.5px; color:var(--tx); padding:4px 0; border-bottom:1px solid var(--ln); }
.kv:last-child { border-bottom: none; }

/* ---------- tables financières */
.tbl { width:100%; border-collapse:collapse; font-size:13px; }
.tbl th { text-align:left; padding:8px 10px; color:var(--mu); font-size:10.5px; letter-spacing:.12em; text-transform:uppercase; font-weight:600; border-bottom:1px solid var(--ln2); white-space:nowrap; background:transparent; }
.tbl td { padding:9px 10px; border-bottom:1px solid var(--ln); color:var(--tx); vertical-align:middle; }
.tbl tr:last-child td { border-bottom:none; }
.tbl, .tbl th, .tbl td, .tbl tr { border-left:none !important; border-right:none !important; border-top:none !important; }
.tbl { border:none !important; margin:0 !important; }
.tbl tr:hover td { background: rgba(255,255,255,.015); }
.tbl .r { text-align:right; } .tbl .c { text-align:center; }
.tbl .t { color:var(--hi); font-weight:600; }
.scroll { overflow-x:auto; -webkit-overflow-scrolling:touch; }

/* ---------- ordres */
.ord { display:grid; grid-template-columns: 210px 1fr; gap: 0; border:1px solid var(--ln); border-radius:10px; overflow:hidden; background:var(--s1); margin-bottom:8px; }
.ord .o-l { padding:13px 15px; border-right:1px solid var(--ln); position:relative; }
.ord .o-l:before { content:""; position:absolute; left:0; top:0; bottom:0; width:3px; background: var(--c); }
.ord .o-r { padding:13px 16px; font-size:13px; color:var(--tx); line-height:1.5; }
.ord .o-act { font-size:14px; font-weight:700; letter-spacing:.06em; color: var(--c); margin-top:5px; }
.ord.exe { background: linear-gradient(90deg, var(--f) 0, transparent 60%); border-color: var(--c2); }
.ord.ctx .o-act { color: var(--sec); font-weight:600; }
@media (max-width: 720px) { .ord { grid-template-columns: 1fr; } .ord .o-l { border-right:none; border-bottom:1px solid var(--ln); } }

/* ---------- diagnostic */
.diag { display:grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap:10px; }
.diag > div { background:var(--s1); border:1px solid var(--ln); border-radius:10px; padding:12px 14px; }
.diag .dh { margin:0 0 6px; font-size:10.5px; letter-spacing:.14em; text-transform:uppercase; font-weight:600; display:flex; justify-content:space-between; }
.di { display:flex; justify-content:space-between; gap:10px; padding:7px 0; border-top:1px solid var(--ln); font-size:12.5px; color:var(--tx); }
.di:first-of-type { border-top:none; }
.di .v { font-family:'JetBrains Mono', monospace; font-size:12px; color:var(--sec); white-space:nowrap; text-align:right; }
.di .n { min-width:0; }
.di .n small { display:block; color:var(--mu); font-size:11px; margin-top:1px; }
@media (max-width: 900px) { .diag { grid-template-columns: 1fr; } }

/* ---------- feux */
.feux { display:inline-flex; gap:4px; align-items:center; vertical-align:middle; }
.feux i { width:10px; height:10px; border-radius:50%; display:inline-block; }
.lights { display:grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap:1px; background:var(--ln); border:1px solid var(--ln); border-radius:10px; overflow:hidden; }
.lights > div { background:var(--s1); padding:12px 14px; }
@media (max-width: 900px) { .lights { grid-template-columns: repeat(2, minmax(0,1fr)); } }

/* ---------- marchés (lignes) */
.mk { display:grid; grid-template-columns: 1.25fr .9fr 1.1fr 1.3fr 1.3fr; gap:14px; align-items:center; padding:12px 14px; border-bottom:1px solid var(--ln); }
.mk:last-child { border-bottom:none; }
.mk .nm { font-weight:600; color:var(--hi); font-size:13.5px; }
@media (max-width: 900px) { .mk { grid-template-columns: 1fr 1fr; } }

/* ---------- journal */
.tl { border-left:1px solid var(--ln2); margin-left:6px; padding-left:16px; }
.tl .ev { position:relative; padding:0 0 14px; }
.tl .ev:before { content:""; position:absolute; left:-21px; top:5px; width:9px; height:9px; border-radius:50%; background:var(--c); box-shadow:0 0 0 3px var(--bg); }

/* ---------- Streamlit */
div[data-testid="stTabs"] [data-baseweb="tab-list"] { gap: 2px; border-bottom: 1px solid var(--ln); }
div[data-testid="stTabs"] button { padding: 8px 14px; }
div[data-testid="stTabs"] button p { font-size: 13.5px; font-weight: 600; letter-spacing:.01em; }
div[data-testid="stExpander"] details { border:1px solid var(--ln) !important; border-radius:10px; background: var(--s1); }
div[data-testid="stExpander"] summary p { font-size:13px; color:var(--sec); }
div[data-testid="stSegmentedControl"] button p, div[data-testid="stRadio"] label p { font-size:12.5px; }
.stAlert { border-radius:10px; }
@media (max-width: 640px) {
  .block-container { padding-left: .7rem !important; padding-right: .7rem !important; padding-top: 2.6rem !important; }
  .cq-v { font-size:18px; } .big { font-size:22px; }
  .sec { flex-direction:column; align-items:flex-start; gap:3px; }
  div[data-testid="stTabs"] button { padding: 6px 9px; } div[data-testid="stTabs"] button p { font-size: 12.5px; }
}
</style>
"""

def badge(txt, niv, lg=False):
    return f'<span class="badge{" lg" if lg else ""}" style="color:{COUL[niv]};background:{FOND[niv]};box-shadow: inset 0 0 0 1px {COUL[niv]}40">{txt}</span>'

def chip(txt, niv):
    return f'<span class="chip" style="color:{COUL[niv]};background:{FOND[niv]}">{txt}</span>'

def point(niv, taille=7):
    return f'<i style="display:inline-block;width:{taille}px;height:{taille}px;border-radius:50%;background:{COUL[niv]};margin-right:6px;vertical-align:1px"></i>'

def bar(frac, niv, repere=None, bande=None):
    """Barre de progression ; repère = trait clair ; bande = intervalle normal (cadre)."""
    f = float(np.clip(frac, 0, 1)) * 100
    mk = f'<b style="left:{float(np.clip(repere, 0, 1)) * 100:.1f}%"></b>' if repere is not None else ""
    bd = ""
    if bande is not None:
        a, b = (float(np.clip(x, 0, 1)) * 100 for x in bande)
        bd = f'<u style="position:absolute;left:{a:.1f}%;width:{max(b - a, 0.5):.1f}%;top:-3px;bottom:-3px;border:1px solid #8a93a5;border-radius:3px;background:rgba(138,147,165,.10)"></u>'
    return f'<div class="bar">{bd}<i style="width:{f:.1f}%;background:{COUL[niv]}"></i>{mk}</div>'

def jauge(valeur, vmax, niv, repere=None, w=150):
    """Demi-cercle : arc rempli jusqu'à valeur / vmax, repère (seuil) en trait clair."""
    r = w / 2 - 10; cx = w / 2; cy = w / 2; h = w / 2 + 6
    def pt(f): a = np.pi * (1 - f); return cx + r * np.cos(a), cy - r * np.sin(a)
    f = float(np.clip(valeur / vmax, 0, 1)); x0, y0 = pt(0); x1, y1 = pt(1); xf, yf = pt(f)
    base = f'<path d="M{x0:.1f},{y0:.1f} A{r:.1f},{r:.1f} 0 0 1 {x1:.1f},{y1:.1f}" stroke="#1a2232" stroke-width="8" fill="none" stroke-linecap="round"/>'
    arc = f'<path d="M{x0:.1f},{y0:.1f} A{r:.1f},{r:.1f} 0 0 1 {xf:.1f},{yf:.1f}" stroke="{COUL[niv]}" stroke-width="8" fill="none" stroke-linecap="round"/>' if f > 0.005 else ""
    mk = ""
    if repere is not None:
        fr = float(np.clip(repere / vmax, 0, 1)); a = np.pi * (1 - fr)
        mk = f'<line x1="{cx + (r - 8) * np.cos(a):.1f}" y1="{cy - (r - 8) * np.sin(a):.1f}" x2="{cx + (r + 8) * np.cos(a):.1f}" y2="{cy - (r + 8) * np.sin(a):.1f}" stroke="#dfe4ec" stroke-width="2"/>'
    return f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{base}{arc}{mk}</svg>'

def jauge_lin(valeur, lo, hi, niv, repere=None, zones=None, w=100):
    """Jauge horizontale compacte : position de la valeur entre lo et hi, repère du seuil, zones colorées [(a, b, niv)]."""
    def x(v): return float(np.clip((v - lo) / (hi - lo), 0, 1)) * 100
    z = "".join(f'<u style="position:absolute;left:{x(a):.1f}%;width:{max(x(b) - x(a), 0):.1f}%;top:0;bottom:0;background:{FOND[n]}"></u>' for a, b, n in (zones or []))
    rp = f'<b style="left:{x(repere):.1f}%"></b>' if repere is not None else ""
    return (f'<div class="bar" style="width:{w}%;height:6px;background:#1a2232">{z}{rp}'
            f'<i style="left:calc({x(valeur):.1f}% - 4px);width:8px;height:8px;top:-1px;border-radius:50%;background:{COUL[niv]}"></i></div>')

def sparkline(vals, niv="info", w=280, h=56, bandes=None, couleur=None):
    v = np.asarray(vals, float); v = v[~np.isnan(v)]
    if len(v) < 2: return ""
    lo, hi = v.min(), v.max()
    if bandes: lo, hi = min(lo, bandes[0]), max(hi, bandes[1])
    rng = hi - lo or 1; W = w - 40 if bandes else w
    xs = np.linspace(2, W, len(v)); ys = h - 4 - (v - lo) / rng * (h - 8)
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys)); c = couleur or COUL[niv]
    area = f'<polygon points="2,{h} {pts} {W:.1f},{h}" fill="{c}" opacity=".07"/>'
    cone = ""
    if bandes:
        yl = h - 4 - (bandes[0] - lo) / rng * (h - 8); yh = h - 4 - (bandes[1] - lo) / rng * (h - 8)
        cone = f'<polygon points="{W:.1f},{ys[-1]:.1f} {w - 2},{yh:.1f} {w - 2},{yl:.1f}" fill="#6e9bf5" opacity=".22"/>'
    return (f'<svg width="100%" height="{h}" viewBox="0 0 {w} {h}" preserveAspectRatio="none">{area}{cone}'
            f'<polyline points="{pts}" fill="none" stroke="{c}" stroke-width="1.6" vector-effect="non-scaling-stroke"/><circle cx="{xs[-1]:.1f}" cy="{ys[-1]:.1f}" r="2.5" fill="{c}"/></svg>')

def feux_html(liste, taille=10):
    """Rangée de pastilles : True = vert, False = éteint, None = donnée absente."""
    out = "".join(f'<i title="{n}" style="width:{taille}px;height:{taille}px;background:{COUL["ok"] if v else ("#2a3446" if v is False else "transparent")};'
                  f'{"" if v is not None else "border:1px dashed #5d6678;"}"></i>' for n, v in liste)
    return f'<span class="feux">{out}</span>'

def carte(html, cls="card", style=""):
    return f'<div class="{cls}" style="{style}">{html}</div>'

def section(titre, aide=""):
    return f'<div class="sec">{titre}{f"<span>{aide}</span>" if aide else ""}</div>'

def kv(lab, val, niv=None):
    c = COUL[niv] if niv else INK["hi"]
    return f'<div class="kv"><span>{lab}</span><span class="num" style="color:{c}">{val}</span></div>'

def table(entetes, lignes, min_w=None):
    """entetes : [(texte, alignement « l » / « r » / « c »)] ; lignes : listes de cellules HTML déjà formatées."""
    al = {"l": "", "r": "r", "c": "c"}
    th = "".join(f'<th class="{al[a]}">{h}</th>' for h, a in entetes)
    tr = "".join("<tr>" + "".join(f'<td class="{al[a]}">{c}</td>' for c, (_, a) in zip(L, entetes)) + "</tr>" for L in lignes)
    return f'<div class="scroll"><table class="tbl" style="{f"min-width:{min_w}px" if min_w else ""}"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'
