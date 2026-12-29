# 🛒 Space Retail Behaviour Analysis

![Tableau de bord sur une scène de synthèse](web/public/media/app-dashboard.jpg)

**In English:** turns video from one fixed shop camera into customer paths, shelf stops, heatmaps and advice. It finds the shelves itself and asks you to approve each one. Python, YOLO11, ByteTrack and Streamlit for the analysis; React and TypeScript for the [demo site](web/). The rest of this page is in French.

Analyse le comportement des clients en magasin à partir d'une vidéo de caméra fixe : trafic, temps de pause par rayon, parcours, conversion et recommandations.

Le tableau de bord s'ouvre sur un **magasin simulé**, ce qui permet de tout découvrir sans vidéo ni modèle. Ces données sont inventées et signalées comme telles.

## Installation

Python 3.11, sans carte graphique. Prévoir environ 2 Go pour les paquets et 350 Mo pour les modèles, téléchargés à la première analyse.

```powershell
py -3.11 -m venv $HOME\.venvs\space-retail
```

```powershell
& $HOME\.venvs\space-retail\Scripts\python.exe -m pip install -r requirements.txt
```

```powershell
& $HOME\.venvs\space-retail\Scripts\python.exe -m streamlit run app.py
```

**Proposition automatique des rayons, en option.** Télécharger `best.pt` (20,5 Mo) depuis [cheesecz/shelf-segmentation](https://huggingface.co/cheesecz/shelf-segmentation) et l'enregistrer sous `models/shelf-seg.pt`. Un fichier `.pt` peut contenir du code : l'application vérifie son empreinte et refuse tout autre fichier.

L'environnement est placé hors du projet, car PyTorch dépasse la longueur de chemin maximale de Windows dans un dossier profond.

## Utilisation

1. Ouvrir **Nouvelle analyse** et choisir une vidéo.
2. L'application repère les rayons et les présente **un par un** : l'étagère en blanc, le sol à compter en couleur. Pour chacun, **accepter**, **refuser**, renommer, changer le type, régler la largeur ou tracer une meilleure zone. L'analyse ne démarre pas tant qu'une section attend une réponse. On peut ensuite ajouter ses propres zones, sur le **sol devant le rayon**, là où se tient le client.
3. En option, ajouter une zone de type **Personnel**, par exemple derrière la caisse, pour ne pas compter les employés comme des clients.
4. Lancer l'analyse. Le résultat est enregistré dans `data/sessions` et s'ouvre dans le tableau de bord.

## Site de présentation

Le dossier `web/` contient un site (Vite, React, TypeScript), en français et en anglais : il explique l'outil et propose une démo interactive sur deux vidéos publiques déjà analysées. Aucun serveur Python n'est nécessaire. Le visiteur peut dessiner sa propre zone : les chiffres sont recalculés dans le navigateur.

**Essayez en direct :** le visiteur peut aussi analyser un extrait ou les 30 premières secondes de sa propre vidéo. Tout se passe dans son navigateur (ONNX Runtime, avec la carte graphique si possible) : la vidéo n'est jamais envoyée. Il accepte, corrige ou refuse les rayons trouvés, comme dans l'application. Sur téléphone, un message renvoie à la démo.

```powershell
npm --prefix web install
```

```powershell
npm --prefix web run dev
```

- **Coordonnées affichées :** `web/src/config.ts`. Un champ vide reste masqué.
- **Publier sur Vercel :** importer ce dépôt et garder les réglages proposés, `vercel.json` s'occupe du reste. Ailleurs, `npm --prefix web run build` crée `web/dist`, à déposer chez n'importe quel hébergeur de fichiers.
- **Mettre à jour la démo :** `scripts/export_web.py` relit les analyses de `data/sessions`. Ne jamais y ajouter une vidéo de vrais clients : les personnes non détectées ne sont pas floutées.
- **Modèles de l'analyse en direct :** `scripts/export_models.py` convertit les deux modèles dans `web/public/models` (demande `pip install onnx`).
- **Même suivi :** `web/src/live` reprend `tracking.py`, `stitch.py` et `shelves.py`. Après un changement, relancer `scripts/export_live_test.py` et `scripts/export_live_shelves.py`, puis les tests : le navigateur doit suivre les mêmes personnes que Python à partir des mêmes détections. Il analyse en 640 pixels quand l'ordinateur est trop lent pour 960, et voit alors moins bien les personnes éloignées.
- **Mêmes calculs :** `npm --prefix web test` vérifie que la version du navigateur donne les chiffres de `analytics.py` sur les deux extraits.

## Fonctionnement

| Étape | Technologie | Fichier |
|---|---|---|
| Proposition des zones, en option | YOLO11s-seg entraîné sur des rayons | `space_retail/shelves.py` |
| Détection des personnes | YOLO11n | `space_retail/pipeline.py` |
| Suivi | ByteTrack, complété par la couleur des vêtements | `space_retail/tracking.py` |
| Recollage des trajectoires coupées | Couleur des vêtements, position, délai | `space_retail/stitch.py` |
| Bras tendus et clients penchés vers le bas, pendant les arrêts | YOLO11n-pose | `space_retail/reach.py` |
| Actions détaillées, en option | VideoMAE (Something-Something V2) | `space_retail/actions.py` |
| Visites, arrêts, parcours, entonnoir | pandas | `space_retail/analytics.py` |
| Profil de chaque rayon et recommandations | Règles explicites et chiffrées | `space_retail/insights.py` |
| Interface | Streamlit, Plotly | `app.py`, `space_retail/charts.py` |

Un **arrêt** est une présence d'au moins 3 s dans un rayon (réglable). Chaque étape de l'entonnoir est un sous-ensemble de la précédente. Une trajectoire qui passe au moins la moitié de son temps dans une zone **Personnel** est exclue de tous les chiffres.

**Durée de calcul mesurée :** 189 s pour un extrait de 65 s avec la recherche des bras tendus (Ryzen 7 7730U, sans carte graphique), contre 165 s en 640 juste avant. Ces durées varient beaucoup sur un même ordinateur portable : le même extrait en 640 avait déjà pris 98 et 121 s. Le temps augmente avec le nombre de clients.

## Limites

- **Rayons proposés : à vérifier.** Un rayon peut être oublié ou en trop. Sur la vidéo d'un vrai magasin, 6 meubles sur 6 sont bien des rayons ou présentoirs, mais plusieurs zones au sol débordent sur la caisse ou l'entrée. L'application ne reconnaît ni la caisse, ni l'entrée, ni l'espace du personnel : c'est à l'utilisateur de les indiquer. Entre deux rayons proches, le sol est partagé au milieu ; un client peut donc être compté au rayon voisin.
- **Bras tendus : un minimum.** Une main cachée par le corps ou par un autre client est manquée. Un geste vers une étagère basse n'est vu que si le client se penche : de profil, d'au moins 30°, main à hauteur de hanche ou plus bas ; face à la caméra, assez pour que la main descende nettement sous les hanches. S'il baisse le bras en restant droit ou s'accroupit le dos droit, il est manqué. Deux gestes à moins d'une seconde d'intervalle comptent pour un. Un geste de moins d'une demi-seconde l'est aussi. Un geste ne dit pas si un produit a été pris, ni lequel. Il n'entre donc ni dans l'entonnoir ni dans les recommandations.
- **VideoMAE : peu fiable ici.** Il a appris sur des gros plans de mains. Sur l'extrait testé, il a manqué tous les gestes visibles. Il faut l'affiner sur des images de magasin.
- **Magasin fréquenté : comptage encore un peu trop élevé.** 42 trajectoires au lieu de 32 sur la partie de contrôle de la vidéo de synthèse, et des taux d'arrêt trop bas (voir plus bas). Ne pas présenter ces totaux comme un nombre exact de clients.
- **Trajectoires, pas clients uniques :** une personne perdue puis retrouvée est recollée si ses vêtements, sa position et le délai (30 s au plus) concordent. Plus l'absence est longue, plus la ressemblance doit être forte. Deux personnes habillées de la même façon, par exemple en uniforme, peuvent être confondues, et une absence de plus de 30 s compte deux fois.
- **Personnel :** seul l'emplacement compte. Un employé qui circule dans les rayons reste compté comme client, et un client arrêté surtout dans la zone du personnel est exclu.
- **Conversion :** un passage en caisse n'est pas un achat. Il faut les données de caisse pour le confirmer.
- **Profils des rayons :** chaque rayon est comparé à la médiane du même magasin (passages, taux d'arrêt), pas à une norme du secteur. Il faut au moins 10 trajectoires et 3 rayons, et un écart d'au moins 20 % qui dépasse la marge d'erreur à 90 %. Aucun des quatre extraits réels n'a assez de clients. Sur la partie de contrôle de la vidéo de synthèse, 3 profils sur 4 sont justes en 960 (1 sur 4 en 640).
- **Recommandations :** elles comparent les rayons entre eux et ne prouvent aucune cause.

## Essai de la proposition des rayons

Quatre extraits, rayons principaux notés à l'œil avant le calcul (seuil de confiance : 0,5).

| | Vaisselle | Huiles | Livres | Boissons |
|---|---|---|---|---|
| Rayons notés et trouvés | 5 sur 5 | 2 sur 2 | 1 sur 1 | 1 sur 1 |
| Zones proposées | 5 | 4 | 1 | 2 |
| Positions des zones dessinées à la main aussi couvertes | 99 % | 99 % | 100 % | 98 % |

- Les deux zones en plus pour les huiles sont de vrais présentoirs, non notés au départ. Celle des boissons est un meuble flou à l'arrière-plan.
- La dernière ligne dit que le client est dans une zone, **pas dans la bonne**. Pour la vaisselle, la table centrale n'avait pas de zone à elle : la plupart des positions de l'allée de gauche passent maintenant à cette table. Rien ne dit laquelle des deux répartitions est juste.
- La taille des zones a été réglée sur ces quatre extraits : la couverture ailleurs reste à mesurer.

## Mesure sur un supermarché de synthèse

Une vidéo NVIDIA : caméra fixe en hauteur, 22 à 23 personnages, positions exactes fournies. Le suivi a été réglé sur les minutes 0 à 3, puis mesuré une seule fois sur les minutes 7 à 10. Les vrais chiffres passent par les mêmes calculs que ceux de l'application, avec les mêmes zones. Une absence de plus de 30 s compte une nouvelle trajectoire, partout.

**Partie de contrôle (minutes 7 à 10).** « Avant » : ByteTrack seul, avec un recollage limité à 10 s.

| | Vérité | Avant (640) | Maintenant (640) | Avant (960) | Maintenant (960) |
|---|---|---|---|---|---|
| Trajectoires | 32 | 89 | **39** | 82 | **42** |
| S'arrêtent à un rayon | 81 % | 31 % | **56 %** | 43 % | **57 %** |
| Fidélité des identités (IDF1) | 100 % | 36 % | **54 %** | 37 % | **63 %** |
| Trajectoires mêlant plusieurs personnes | 0 | 17 | **7** | 20 | **9** |
| Profils de rayon identiques | – | 1 sur 4 | 1 sur 4 | 1 sur 4 | **3 sur 4** |

Sur la partie de réglage : 39 (640) et 40 (960) trajectoires pour 34 réelles, au lieu de 86 et 88.

**Deuxième contrôle (minutes 10 à 13), et essai d'un détecteur plus gros.** YOLO11s, sans rien régler, comparé à YOLO11n, celui de l'application. Règle fixée avant de voir les résultats : l'adopter seulement s'il améliore l'identité **et** le taux d'arrêt sur les deux parties, à vitesse comparable.

| | YOLO11n 640 | YOLO11n 960 | YOLO11s 640 | YOLO11s 960 |
|---|---|---|---|---|
| Détection, par image | 65 ms | 105 ms | 128 ms | 239 ms |
| Trajectoires, minutes 7 à 10 (réel : 32) | 39 | 42 | 41 | 47 |
| Trajectoires, minutes 10 à 13 (réel : 29) | 29 | 30 | 32 | 33 |
| Fidélité des identités (IDF1), les deux parties | 54 % et 65 % | 63 % et 69 % | 60 % et 66 % | 65 % et 71 % |
| S'arrêtent à un rayon (réel : 81 % et 90 %) | 56 % et 76 % | 57 % et 87 % | 61 % et 84 % | 51 % et 88 % |
| Profils de rayon identiques, sur 4 | 1 et 2 | 3 et 2 | 3 et 2 | 3 et 2 |

YOLO11s n'est pas retenu : en 640, il est plus lent que YOLO11n en 960 et confond plus les personnes ; en 960, il trouve plus de personnes éloignées, mais le gain d'identité est faible, le taux d'arrêt baisse sur une partie et la détection est deux fois plus lente. Avant le nouveau suivi, les minutes 10 à 13 donnaient 63 (640) et 55 (960) trajectoires.

- **Pourquoi c'était faux :** ByteTrack ne regarde que la position. Deux personnes qui se croisent échangeaient leurs numéros, et une personne cachée plus de 10 s était recomptée.
- **Un total proche ne veut pas dire que tout est juste.** Des erreurs opposées se compensent : une même trajectoire est encore coupée en deux à quatre morceaux en moyenne, et quelques trajectoires mêlent plusieurs personnes. Les taux d'arrêt restent trop bas.
- **960 est la résolution par défaut.** L'identité et le taux d'arrêt y sont meilleurs qu'en 640 sur les deux parties (d'un point seulement pour le taux d'arrêt de la première), pour une détection environ 60 % plus longue. Le total de trajectoires, lui, n'est pas meilleur : 42 au lieu de 39 (réel : 32), et 30 au lieu de 29 (réel : 29). 640 reste disponible pour un essai rapide.
- **Personnes petites ou en partie cachées :** elles sont encore souvent manquées. Le nouveau suivi ne change pas la détection.
- **Rayons proposés :** 4 des 6 présentoirs notés à l'œil avant le calcul, aucune caisse prise pour un rayon. Les zones sont trop profondes pour cette caméra haute et débordent sur les caisses.
- Le réglage et la mesure viennent de la même caméra et des mêmes personnages, qui marchent sans vraiment faire leurs courses. L'essai mesure le suivi, pas le comportement ni les gestes, et une image de synthèse n'est pas une vraie caméra.

## Essai sur une vraie vidéo

Extrait de 65 s, caméra fixe, six clients identifiés à l'œil.

L'application compte 6 clients. Le premier recollage avait été réglé sur ce même extrait : ce résultat montre que la méthode fonctionne ici, pas sa précision ailleurs.

**Bras tendus.** Gestes notés à l'œil, seconde par seconde, moments douteux exclus. Règle réglée sur les 33 premières secondes, puis mesurée une seule fois sur la suite :

| | Réglage (7 à 33 s) | Mesure (34 à 65 s) |
|---|---|---|
| Secondes de geste trouvées | 14 sur 16 | 12 sur 25 |
| Fausses alertes | 0 sur 41 | 0 sur 96 |

Sur la partie mesurée, 4 gestes distincts sur 6 sont trouvés. Les deux manqués viennent du même client, dont le bras est en grande partie caché.

**Bras tendus, vue de côté.** Même règle, sans aucun réglage (avant l'ajout des clients penchés), sur deux nouveaux extraits d'une personne au premier plan. Gestes notés à l'œil toutes les demi-secondes avant le calcul, moments douteux exclus :

| | Boissons (23 s) | Livres (24 s) |
|---|---|---|
| Instants de geste trouvés | 24 sur 24 | 0 sur 6 |
| Fausses alertes | 5 sur 18 | 0 sur 31 |

- **Boissons :** bras tendus vers le haut et sur le côté, tous trouvés. Les fausses alertes sont un seul moment de 2 s où la main reste en l'air entre deux gestes ; l'application compte donc un geste au lieu de deux.
- **Livres :** un geste très bref et deux gestes vers l'étagère du bas, tous manqués. Lire un livre tenu devant soi ne déclenche rien.
- **Comptage :** 1 personne sur 1 pour les livres. 2 sur 2 pour les boissons (3 avant le nouveau suivi : une forme floue du fond était prise pour un client). Pour les huiles, 2 sur 3 : la troisième personne, floue, au fond, n'est suivie que 0,96 s à la fin, juste sous le minimum de 1 s.

**Clients penchés, ajouté ensuite.** La règle a été réglée sur ces trois mêmes extraits : ce n'est pas une mesure de sa précision. Elle trouve un des deux gestes vers l'étagère du bas (livres : 1 instant sur 6 au lieu de 0) ; pour l'autre, la personne reste droite. Aucune fausse alerte en plus et aucun autre résultat changé sur les trois extraits.

Mesure sur un nouvel extrait (huiles, 18 s), sans rien régler, gestes notés à l'œil avant le calcul :

| | Huiles (18 s) |
|---|---|
| Gestes trouvés | 1 sur 2 |
| Instants de geste trouvés | 2 sur 7 |
| Fausses alertes | 0 sur 26 |

Le premier geste, penché sur le côté, est trouvé. Le second, penché face à la caméra, est manqué : à l'image, le buste ne s'incline presque pas. Marcher avec un bidon dans chaque main ne déclenche rien.

**Clients penchés face à la caméra, ajouté après cette mesure.** Vu de face, le buste paraît plus court et la main descend loin sous les hanches. Avec ce signal, l'extrait passe à 6 instants sur 7, toujours sans fausse alerte, et les trois autres extraits ne changent pas. Les deux gestes, trop rapprochés, sont comptés comme un seul. Ce signal a été réglé sur cet extrait : sa précision reste à mesurer sur un autre.

La vue de côté aide donc surtout pour les étagères hautes et moyennes. Quatre extraits et peu de personnes : ces chiffres ne sont pas une précision générale.

Vidéos :

- `store-aisle-detection.mp4`, [Intel IoT DevKit sample-videos](https://github.com/intel-iot-devkit/sample-videos), licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). À placer dans `data/samples`.
- [Looking at books](https://www.pexels.com/video/looking-at-books-17833067/), Konsta Nurkkala, et [Woman in Liquor Section of a Shopping Mall](https://www.pexels.com/video/woman-in-liquor-section-of-a-shopping-mall-5100067/), Gustavo Fring, et [A Man Getting Cooking Oil in a Hypermarket Shop](https://www.pexels.com/video/a-man-getting-cooking-oil-in-a-hypermarket-shop-8551735/), TP Motion, [licence Pexels](https://www.pexels.com/license/).

- `nvidia-scene071-cam0645/`, [PhysicalAI-SmartSpaces](https://huggingface.co/datasets/nvidia/PhysicalAI-SmartSpaces), NVIDIA, licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) : `MTMC_Tracking_2024/test/scene_071`, caméra 0645 et `ground_truth.txt`.

Les versions annotées ajoutent zones, cadres et floutage.

## Vie privée

Le traitement est local. Dans la vidéo annotée, le haut de chaque silhouette détectée est flouté (au moins 40 % de sa hauteur, davantage si un bras est levé, et jusqu'à toute la silhouette si le bas de l'image coupe la personne) ; une personne non détectée ne l'est pas. Vérifier la vidéo avant de la partager. La vidéo d'origine, elle, est conservée non floutée dans `data/uploads`. Filmer des clients relève du RGPD : information, base légale et durée de conservation sont à valider avant tout usage réel.

## Licences

Le code de ce dépôt est sous licence [AGPL-3.0](LICENSE). Les vidéos de démonstration gardent leur propre licence, indiquée plus haut et au bas du site.

Le modèle de rayons est annoncé sous licence MIT par son auteur, mais il dérive de YOLO11, donc d'Ultralytics. Ultralytics YOLO est sous AGPL-3.0, et les poids VideoMAE sont à usage non commercial. Pour un client payant, prévoir une licence Ultralytics et d'autres poids pour les actions.

## Tests

```powershell
& $HOME\.venvs\space-retail\Scripts\python.exe -m pytest -q
```

Vérification avec les vrais modèles, sur un clip fabriqué à partir d'une photo :

```powershell
& $HOME\.venvs\space-retail\Scripts\python.exe scripts\check_models.py
```
