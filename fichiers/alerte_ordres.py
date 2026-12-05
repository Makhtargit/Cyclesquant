"""Alerte du soir : prévient seulement quand il y a un ordre à passer à la clôture.
    python fichiers/alerte_ordres.py            # passage normal (GitHub Actions, vers 15 h 15 à New York)
    python fichiers/alerte_ordres.py --test     # envoie un message d'essai, quel que soit l'état du système
    python fichiers/alerte_ordres.py --force    # calcule et envoie s'il y a un ordre, à n'importe quelle heure

Les ordres sont calculés avec la même règle que l'application (boussoles/ordres.py), sur les cours du moment :
à 15 h 15 à New York, le cours est presque celui de la clôture. Vérifie toujours dans l'application avant de passer l'ordre.

Canaux (réglages secrets de GitHub, jamais dans un fichier du dépôt) :
- NTFY_TOPIC : nom de canal ntfy (application ntfy sur le téléphone) ; choisis un nom long et impossible à deviner ;
- ou SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, ALERTE_DEST : envoi d'un courriel ;
- CAPITAL_PLUS_HAUT, CAPITAL_ACTUEL (facultatifs) : quantités d'actions et contrôle du break."""
import sys, os, json, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd

def envoyer(titre, texte, urgent=False):
    ok = False
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if topic:
        try:
            import requests
            r = requests.post("https://ntfy.sh/", json={"topic": topic, "title": titre, "message": texte, "priority": 4 if urgent else 3}, timeout=30)
            ok = r.status_code < 300; print("ntfy :", r.status_code)
        except Exception as ex: print("ntfy en échec :", ex)
    if os.environ.get("SMTP_HOST") and os.environ.get("ALERTE_DEST"):
        try:
            import smtplib
            from email.message import EmailMessage
            m = EmailMessage(); m["Subject"] = titre; m["From"] = os.environ.get("SMTP_USER", ""); m["To"] = os.environ["ALERTE_DEST"]; m.set_content(texte)
            with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", "587")), timeout=30) as s:
                s.starttls(); s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"]); s.send_message(m)
            ok = True; print("courriel envoyé")
        except Exception as ex: print("courriel en échec :", ex)
    if not ok: print("aucun canal configuré ou envoi impossible :\n" + titre + "\n" + texte)
    return ok

def main():
    args = set(sys.argv[1:])
    if "--test" in args:
        envoyer("CyclesQuant · essai", "L’alerte fonctionne. Tu recevras un message seulement les jours où un ordre est à passer à la clôture."); return
    ny = pd.Timestamp.now(tz="America/New_York")
    if "--force" not in args:
        if ny.weekday() >= 5: print("week-end"); return
        if not (dt.time(14, 45) <= ny.time() <= dt.time(15, 45)):
            print(f"hors fenêtre ({ny:%H:%M} à New York) : l'autre passage s'en charge"); return
    from boussoles.donnees import tout_charger
    from boussoles.regles import MARCHES, SP
    from boussoles.modele import ligne_journal, pf_du_jour
    from boussoles.calcul import etat_break, nb
    from boussoles import ordres as ORDRE
    D, src = tout_charger(MARCHES)
    seances = D["vix"].index[D["vix"].index <= min(D["vix"].index[-1], D[SP].index[-1])]
    asof = seances[-1]
    if "--force" not in args and asof.date() != ny.date():
        print(f"pas de séance aujourd'hui (dernière : {asof.date()})"); return
    hier = seances[-2]
    _, pos0, _, _ = ligne_journal(D, hier, None)
    _, pos1, B, _ = ligne_journal(D, asof, {"positions": json.dumps(pos0)})
    k2 = bool(B.get("actif"))
    _, PF, E, O, OT, TI = pf_du_jour(D, asof)
    hi, now = float(os.environ.get("CAPITAL_PLUS_HAUT", 0) or 0), float(os.environ.get("CAPITAL_ACTUEL", 0) or 0)
    dd = (now / hi - 1) if hi > 0 and now > 0 else None
    tc = (D.get("titres") or {}).get("close", pd.DataFrame())
    def prix(t):
        try: x = tc[t].loc[:asof].dropna(); return float(x.iloc[-1]) if len(x) else None
        except Exception: return None
    def fmt(L):
        out = []
        for t, w in L:
            pr = prix(t)
            if now and pr: q = int(w * now // pr); out.append(f"{t} {q} action{'s' if q > 1 else ''} (≈ {q * pr:,.0f} $)".replace(",", " "))
            else: out.append(f"{t} {nb(w * 100, 1)} %")
        return " · ".join(out)
    NOMP = {"SOX": "Semi-conducteurs", "Logiciel": "Logiciel", "NDX": "Nasdaq 100", "Or": "Or · mines + PHYS", "Or-VIX": "Or · rebond après panique"}
    lignes = []
    for n in ["SOX", "Logiciel", "NDX", "Or", "Or-VIX"]:
        p_ = (PF or {}).get("parts", {}).get(n)
        if p_ is None: continue
        a, b = pos0.get(n, []), pos1.get(n, [])
        o, niv = ORDRE.action(n, a, b, k2, p_.get("dedans"), dd)
        if not ORDRE.est_ordre(o): continue
        ta = {t for t, _ in a}
        det = (fmt(a) if o.startswith("VENDRE") or o == "TOUT VENDRE" else
               ("vendre " + ", ".join(sorted(ta - {t for t, _ in b})) + " · acheter " + fmt([x for x in b if x[0] not in ta]) if o.startswith("REMPLACER") else fmt(b)))
        lignes.append(f"• {NOMP[n]} : {o}\n   {det}")
    if not lignes:
        print(f"{asof.date()} : aucun ordre, pas de message"); return
    texte = ("\n".join(lignes) + f"\n\nCalculé à {ny:%H:%M} (New York) sur les cours du moment. Vérifie dans CyclesQuant, puis passe des ordres au cours de clôture avant 15 h 50 à New York."
             + ("\nBlocage K2 actif : aucune entrée tech nouvelle." if k2 else ""))
    envoyer(f"CyclesQuant · {len(lignes)} ordre{'s' if len(lignes) > 1 else ''} à la clôture du {asof:%d/%m}", texte, urgent=True)

if __name__ == "__main__":
    main()
