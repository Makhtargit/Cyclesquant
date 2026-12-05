# Alerte du soir : un message seulement quand il y a un ordre à passer

Chaque jour de semaine, vers 21 h 15 (heure de Paris), GitHub calcule les ordres avec la même règle que l'application.
- **S'il n'y a rien à faire** : aucun message. Tu n'ouvres ni l'application ni ton broker.
- **S'il y a un ordre** : tu reçois la liste (part, ordre, titres, quantités si le capital est renseigné). Tu ouvres CyclesQuant pour vérifier, puis tu passes des ordres au cours de clôture avant 21 h 50.

## Installation (une fois, 10 minutes)
1. **Les fichiers.**
   - Copie `fichiers/alerte_ordres.py` et `boussoles/ordres.py` dans le dossier `boussoles_en_ligne` du dépôt, comme les autres fichiers.
   - Crée le fichier `.github/workflows/alerte.yml` à la racine du dépôt, avec le contenu de `alerte.yml`.
2. **Le téléphone** (le plus simple) :
   - installe l'application gratuite **ntfy** ;
   - touche « + » et choisis un nom de canal long et impossible à deviner, par exemple `cq-` suivi de 20 lettres et chiffres au hasard. Ce nom sert de mot de passe : ne le mets dans aucun fichier.
3. **Les réglages secrets de GitHub** : dépôt → Settings → Secrets and variables → Actions → New repository secret.
   - `NTFY_TOPIC` : le nom du canal.
   - Facultatif : `CAPITAL_PLUS_HAUT` et `CAPITAL_ACTUEL`, pour les quantités d'actions et le contrôle du break.
   - Par courriel plutôt que par ntfy : `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` (mot de passe d'application) et `ALERTE_DEST`.
4. **L'essai** : onglet Actions → « Alerte des ordres du soir » → « Run workflow ». Tu dois recevoir « L'alerte fonctionne ».

## Limites
- Le calcul se fait à 15 h 15 à New York sur les cours du moment, pas sur la clôture. Un ordre peut apparaître ou disparaître dans les 45 dernières minutes : vérifie toujours dans l'application avant de passer l'ordre.
- Les tâches planifiées de GitHub partent parfois avec 5 à 20 minutes de retard. La marge jusqu'à 21 h 50 couvre ce cas.
- Une alerte peut ne pas arriver (panne de GitHub, de Yahoo ou de ntfy). Les jours où l'encadré « Demain » de l'application montre un niveau **PROCHE**, ouvre quand même CyclesQuant vers 21 h 15.
- Le message passe par les serveurs de ntfy. Il contient les titres et les quantités, jamais ton nom ni ton compte.
