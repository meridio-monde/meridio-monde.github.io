# Meridio · Le monde, en clair

Média d'actualité internationale expliquée, publié gratuitement sur GitHub Pages et actualisé automatiquement chaque matin.

## Ce qui tourne tout seul

Chaque jour vers 5 h 23 (heure de Paris), l'action **Publier Meridio** (`.github/workflows/publier.yml`) :

1. collecte les titres des flux publics listés dans `config.json` (titre, date et lien uniquement : aucun texte d'article n'est copié) ;
2. récupère les taux de change de référence de la BCE ;
3. régénère la une, le fil du jour, une page HTML par sujet, le plan du site (`sitemap.xml`), `robots.txt` et le flux RSS ;
4. publie le site et prévient les moteurs de recherche (IndexNow : Bing, Yandex, Seznam, Naver).

Le fil est archivé dans `data/fil.json`. Si une source ne répond pas, elle est ignorée ; si aucune ne répond, le fil de la veille reste en ligne avec sa date d'origine.

Pour publier immédiatement : onglet **Actions** → **Publier Meridio** → **Run workflow**.

## Réglages (`config.json`)

| Champ | À quoi il sert |
|---|---|
| `contact_email` | Adresse affichée dans les mentions légales et la politique de confidentialité. Vide : le contact passe par les « Issues » GitHub du projet. |
| `editor` | Identité de l'éditeur. Vide : régime de l'éditeur non professionnel anonyme (art. 6-III-2 LCEN). **Obligatoire dès que le site vous rapporte de l'argent.** |
| `goatcounter_code` | Active la mesure d'audience anonyme et la page « Audience du site ». |
| `google_site_verification`, `bing_site_verification` | Codes de vérification de Google Search Console et Bing Webmaster Tools. |
| `support` | Liens Ko-fi, Liberapay, Stripe Payment Link, lettre payante : les boutons de la page « Soutenir » s'activent dès qu'un lien est renseigné. |
| `custom_domain` | Votre nom de domaine, si vous en achetez un (ex. `meridio.fr`). |
| `feeds` | Les sources du fil. |

Après toute modification, l'action se relance d'elle-même.

## Tableau de bord d'audience (gratuit, sans cookie)

1. Créez un compte sur [goatcounter.com](https://www.goatcounter.com/signup) en choisissant un code, par exemple `meridio`.
2. Dans GoatCounter, **Settings** : cochez *Allow adding visitor counts on your website* et, pour un tableau de bord public, *Make dashboard viewable by anyone*.
3. Mettez `"goatcounter_code": "meridio"` dans `config.json`.

Le tableau de bord est alors à l'adresse `https://meridio.goatcounter.com`, et le site affiche le total des visites sur sa page « Audience ».

## Être trouvé

- [Google Search Console](https://search.google.com/search-console) : ajoutez le site (préfixe d'URL), choisissez la vérification par balise HTML, copiez le code dans `google_site_verification`, puis soumettez `sitemap.xml`.
- [Bing Webmaster Tools](https://www.bing.com/webmasters) : importez depuis Google Search Console, ou procédez de la même façon avec `bing_site_verification`.
- Partagez les liens d'articles (`a-….html`) : chaque page a son titre, sa description et son image d'aperçu pour les réseaux sociaux.

## Construire en local

```bash
python3 scripts/build.py            # collecte + construction dans dist/
python3 scripts/build.py --offline  # sans réseau, avec le fil archivé
python3 -m http.server -d dist 8000
```

## Structure

- `site/` : le site (gabarit `shell.html`, contenus `pages.json`, styles, globe 3D, images, polices, three.js hébergé localement).
- `scripts/build.py` : collecte et construction (Python standard, sans dépendance).
- `data/fil.json` : archive du fil.
- `config.json` : réglages.

## Agent autonome (site + Bluesky)

« À la une aujourd'hui », les derniers titres par rubrique, les repères chiffrés et l'agenda sont refaits à chaque publication par `scripts/fraicheur.py`. Les articles de fond gardent leur date.

- **Chaque matin** (`publier.yml`, planifié) : collecte, site, déploiement, puis un seul post Bluesky avec image (`scripts/bluesky.py`, `scripts/visuel.py`). Aucun post lors d'un simple push.
- **Vers 7 h 40**, l'agent contrôle chaque jour le site, les flux et le post, et répare si besoin. **Le lundi seulement**, il lit les statistiques et le journal, puis fait 1 à 3 améliorations, inscrites dans `data/journal-agent.json`.
- **Réglages des posts** : `data/strategie.json` (écrit par l'agent ; toute valeur absente ou invalide retombe sur la valeur par défaut).
- **Mesure** : chaque lien porte `utm_campaign=AAAA-MM-JJ`, donc GoatCounter compte les visites de chaque post. Les clics vers Ko-fi sont l'événement `clic-kofi`, sans cookie.
- **Bouton d'arrêt** : `"agent_actif": false` dans `config.json` stoppe les posts et l'agent.
- **Essais sans publier** : `python scripts/bluesky.py exemples --out exemples` ou `python scripts/bluesky.py post --dry-run --out essai` (nécessite Pillow).
- **Relancer à la main** : Actions > Publier Meridio > Run workflow, choix Bluesky « rien », « profil » ou « tout » (un post par jour au maximum).
- **Formats** : `essentiel` (carrousel sur vue satellite), `explique` (carte cliquable vers une fiche), `chiffre` (courbe, données dans `data/series.json`), `quiz` (question tirée des fiches), `article` (article du lundi, une fois), `soutien`. Un format sans matière laisse la place au suivant.
- Polices (Space Grotesk, Inter, DejaVu) : licences dans `scripts/fonts/`.

## Visibilité et revenus

`scripts/croissance.py` gère les titres et descriptions Google (`SEO`), les liens internes lisibles par les robots, les quiz (`QUIZ` donne la bonne réponse), les boutons de partage et l'encart Ko-fi. Aucun appel au don sur Géopolitique, Société ou un sujet lié à un conflit. Les images d'aperçu sont dans `site/img/og/`.

`scripts/outils.py` crée les pages d'outils (convertisseur, crédit, épargne, pouvoir d'achat, pétrole, quiz). Elles visent des recherches précises, où un jeune site a plus de chances que sur l'actualité. Un nouvel outil : une entrée dans `OUTILS`, une fonction de page, la même formule dans `CALC` (site/app.js) et une image dans `site/img/og/`. Uniquement des formules sûres et des chiffres collectés par le site.

Le lien vers le guide PDF (`support.guide`) ne s'affiche que lorsque `editor.name` est rempli : une vente demande un vendeur identifié.

Étapes des revenus, à proposer au propriétaire et jamais activées seules : dons et guide PDF sur Ko-fi dès maintenant ; livres en lien partenaire signalé vers 1 000 visites par mois ; lettre payante ou publicité sans cookie vers 10 000.

## Article du lundi

Un article par semaine, rédigé par l'agent : `content/articles/<adresse-courte>.json`. Contrôle : `python3 scripts/articles.py`. Un fichier non conforme n'est pas publié.

```json
{"titre": "20 à 110 caractères", "rubrique": "macroeconomie | marches | entreprises | technologie | energie-climat | sciences",
 "date": "2026-12-28", "chapo": "80 à 260 caractères",
 "sections": [{"titre": "…", "paragraphes": [{"type": "fait | declaration | analyse", "texte": "…", "sources": [1, 2]}]}],
 "important": "…", "ensuite": "…", "comprendre": ["2 à 5 points"],
 "chiffres": [{"valeur": "2,75 %", "legende": "unité, période, source"}], "fiches": ["comprendre-inflation"], "outils": ["calcul-credit-immobilier"],
 "sources": [{"nom": "BCE", "url": "https://…", "date": "2026-12-17"}],
 "corrections": [{"date": "2026-12-29", "texte": "…"}]}
```

Géopolitique, Société et sujets sensibles (conflits, élections, victimes, accusations, santé) : validation humaine obligatoire.

Style (articles et textes du site) : phrases courtes, mots de tous les jours, voix active. On dit « vous », on commence par le fait, on varie le rythme. Pas de tiret long, de formule creuse (« dans un contexte de », « force est de constater », « enjeu majeur »), de liste de trois par réflexe ni de conclusion vague. Alléger ne change jamais un fait, un chiffre ou une citation, et la mention IA reste visible.
