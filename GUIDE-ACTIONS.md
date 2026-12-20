# Guide express : faire connaître Meridio et commencer à gagner de l'argent (100 % gratuit)

> **Version gratuite (choisie)** : le site reste à l'adresse **https://quentinniel1403-beep.github.io/Meridio/**, avec HTTPS inclus.
> Les étapes 1 à 3 (domaine payant) sont **facultatives**, tu peux passer directement à l'étape 4.
> ⚠️ Dans GitHub → Settings → Pages, le champ *Custom domain* doit rester **vide** tant que tu n'as pas acheté de domaine. Sinon, le site devient inaccessible.
>
> Tableau de bord : **https://quentinniel1403-beep.github.io/Meridio/tableau-de-bord.html**

Compte environ 45 minutes en tout, faisable sur iPad. Fais les étapes dans l'ordre.
Pour chaque étape, il y a un lien direct, quoi cliquer, et ce qu'il faut **m'envoyer** (ou écrire toi-même dans `config.json`).

> Aucun des codes demandés ici n'est secret : tu peux me les coller dans le chat sans risque.
> Ne m'envoie jamais de mot de passe.

---

## Étape 1 : acheter le domaine (≈ 10 min, 7 à 12 €/an)

**Nom recommandé : `meridio.fr`**. Court, facile à retenir, et un `.fr` inspire confiance aux lecteurs français et à Google France.

Autres noms possibles, par ordre de préférence :

| Nom | Prix indicatif | Pourquoi |
|---|---|---|
| `meridio.fr` | ≈ 7 €/an | Le meilleur choix : la marque seule, en .fr |
| `lemondeenclair.fr` | ≈ 7 €/an | Reprend le slogan, contient « monde » que les gens tapent dans Google |
| `meridio.info` | ≈ 3 € la 1re année, puis ≈ 25 €/an | Bien pour un site d'information |
| `meridio-actu.fr` | ≈ 7 €/an | Solution de repli si `meridio.fr` est pris |

1. Ouvre **https://www.ovhcloud.com/fr/domains/** (OVH est français, le support est en français).
2. Tape `meridio.fr` et regarde s'il est disponible. S'il est pris, essaie le suivant de la liste.
3. Ajoute-le au panier. **Ne prends aucune option payante** : pas d'hébergement, pas d'e-mail, pas de « DNS Anycast ». GitHub héberge le site gratuitement.
4. Crée ton compte et paie.

Autres registraires possibles : https://porkbun.com (souvent moins cher, en anglais) ou https://www.gandi.net.

---

## Étape 2 : relier le domaine à GitHub (≈ 10 min)

Sur OVH : **https://www.ovh.com/manager/** → *Web Cloud* → *Noms de domaine* → ton domaine → onglet **Zone DNS**.

1. **Supprime** les entrées de type `A`, `AAAA` et `CNAME` déjà présentes pour `meridio.fr` et `www.meridio.fr` : elles pointent vers la page de parking d'OVH. Bouton « … » à droite de chaque ligne, puis *Supprimer l'entrée*.
2. Clique sur **Ajouter une entrée** et crée ces 5 entrées, une par une :

| Type | Sous-domaine | Cible |
|---|---|---|
| A | *(laisser vide)* | `185.199.108.153` |
| A | *(laisser vide)* | `185.199.109.153` |
| A | *(laisser vide)* | `185.199.110.153` |
| A | *(laisser vide)* | `185.199.111.153` |
| CNAME | `www` | `quentinniel1403-beep.github.io.` *(avec le point final)* |

La propagation peut prendre de quelques minutes à quelques heures.

---

## Étape 3 : déclarer le domaine dans GitHub (≈ 3 min)

1. *(Recommandé, contre le vol de domaine)* Ouvre **https://github.com/settings/pages**, puis **Add a domain**. Tape `meridio.fr` et suis les instructions : il faut ajouter une entrée `TXT` dans la zone DNS OVH, comme à l'étape 2. Termine par **Verify**.
2. Ouvre **https://github.com/quentinniel1403-beep/Meridio/settings/pages**.
3. Dans **Custom domain**, tape `meridio.fr` puis **Save**. Attends que la coche verte apparaisse (quelques minutes à quelques heures).
4. Coche **Enforce HTTPS**. Le site devient sécurisé (cadenas) gratuitement.

👉 **Envoie-moi :** « domaine = meridio.fr ». Je mettrai à jour `config.json`, ce qui corrige les liens, le sitemap et le référencement.

---

## Étape 4 : statistiques de visite avec GoatCounter (≈ 5 min, gratuit, sans cookie, conforme CNIL)

1. Ouvre **https://www.goatcounter.com/signup**.
2. **Code** : choisis `meridio`. Ton tableau de bord sera alors `https://meridio.goatcounter.com`.
3. Renseigne un e-mail et un mot de passe, puis valide l'e-mail reçu.
4. Dans *Settings*, coche **« Allow adding visitor counts on your website »** : cela fait apparaître le compteur public sur la page Audience.
5. *(Pour que je puisse lire les chiffres et améliorer le site seul)* : *Settings* → **API** → *Create new token*, avec la permission « Read statistics ». Copie le jeton, puis ajoute-le **toi-même** dans GitHub (pas dans le chat, celui-là est secret) :
   **https://github.com/quentinniel1403-beep/Meridio/settings/secrets/actions/new**
   - Name : `GOATCOUNTER_TOKEN`
   - Secret : colle le jeton → **Add secret**

👉 **Envoie-moi :** le code choisi (par ex. `meridio`) et dis-moi si le secret est ajouté.

---

## Étape 5 : apparaître dans Google (≈ 5 min)

1. Ouvre **https://search.google.com/search-console**.
2. Ajoute une propriété, puis choisis **Préfixe de l'URL** et tape `https://quentinniel1403-beep.github.io/Meridio/` (ou ton domaine si tu en as acheté un).
3. Comme méthode de validation, choisis **Balise HTML**. Google affiche une ligne qui ressemble à :
   `<meta name="google-site-verification" content="AbC123xyz..." />`
4. 👉 **Envoie-moi** seulement la valeur entre guillemets de `content="…"`. Je l'ajoute, le site se reconstruit, puis tu cliques sur **Valider**.
5. Une fois validé : menu **Sitemaps**, tape `sitemap.xml`, puis **Envoyer**.

## Étape 6 : apparaître dans Bing, Ecosia, DuckDuckGo et Qwant (≈ 2 min)

1. Ouvre **https://www.bing.com/webmasters**.
2. Choisis **Importer depuis Google Search Console** : un clic suffit, tout est repris, sitemap compris.

---

## Étape 7 : recevoir de l'argent (≈ 10 min)

Commence par les dons. C'est ce qui marche le plus vite pour un petit site, et c'est sans engagement.

1. **Ko-fi** (dons ponctuels, carte ou PayPal) : **https://ko-fi.com** → *Start a page*. Ton lien ressemblera à `https://ko-fi.com/meridio`.
   Pour recevoir l'argent, relie ton compte PayPal ou Stripe dans *Settings* → *Payments*.
2. **Liberapay** (dons mensuels, association française à but non lucratif) : **https://liberapay.com/sign-up**. Ton lien ressemblera à `https://liberapay.com/meridio`.

👉 **Envoie-moi** tes liens Ko-fi et Liberapay. Les boutons apparaîtront automatiquement sur la page « Soutenir ».

> ⚠️ **Obligation légale** : dès que le site te rapporte de l'argent, tu n'es plus un éditeur « non professionnel ». La loi (LCEN) impose alors d'afficher ton nom (ou ta raison sociale) et ton adresse dans les mentions légales, ou bien le nom de l'hébergeur qui détient tes coordonnées.
> Envoie-moi, quand tu es prêt, le nom et l'adresse à afficher (une adresse de domiciliation fonctionne).

---

## Plus tard (quand le site aura du trafic, vers 1 000 visites par mois)

| Quoi | Lien | À quoi ça sert |
|---|---|---|
| Statut micro-entrepreneur | https://autoentrepreneur.urssaf.fr | Gratuit. Obligatoire dès que les revenus deviennent réguliers (déclaration des recettes) |
| Stripe Payment Links | https://dashboard.stripe.com/payment-links | Vendre l'abonnement « Meridio+ » (lettre premium) |
| Google AdSense | https://adsense.google.com | Publicité. **Attention** : il faut alors un bandeau de consentement aux cookies (CNIL). Je l'ajouterai à ce moment-là |

---

## Modifier toi-même `config.json` (optionnel)

Si tu préfères ne pas passer par moi :
**https://github.com/quentinniel1403-beep/Meridio/edit/main/config.json**
Remplis la valeur entre guillemets, par exemple `"goatcounter_code": "meridio"`, puis **Commit changes**. Le site se reconstruit tout seul en 2 minutes environ.

## Récapitulatif de ce qu'il faut m'envoyer

- [ ] le domaine acheté
- [ ] le code GoatCounter, plus la confirmation que le secret `GOATCOUNTER_TOKEN` est ajouté
- [ ] la valeur `content` de Google Search Console
- [ ] les liens Ko-fi et Liberapay
- [ ] *(quand ça rapporte)* le nom et l'adresse pour les mentions légales
