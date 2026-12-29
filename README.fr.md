<div align="center">

<a href="https://retail.abde.live/?lang=fr"><img src="docs/images/banniere.png" alt="Space Retail : ce que font vos clients devant vos rayons. retail.abde.live" width="100%"></a>

<br>

[![Site en ligne](https://img.shields.io/badge/Site-retail.abde.live-0f62fe?style=flat-square)](https://retail.abde.live/?lang=fr)
[![Essayer en direct](https://img.shields.io/badge/Essayer-en_direct-0f62fe?style=flat-square)](https://retail.abde.live/?lang=fr#live)
[![Tests](https://github.com/Abde03/space-retail/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Abde03/space-retail/actions/workflows/tests.yml)
[![Licence AGPL-3.0](https://img.shields.io/badge/Licence-AGPL--3.0-161616?style=flat-square)](LICENSE)

![Python 3.11](https://img.shields.io/badge/Python-3.11-393939?style=flat-square&logo=python&logoColor=white)
![YOLO11](https://img.shields.io/badge/YOLO11-ByteTrack-393939?style=flat-square)
![Streamlit](https://img.shields.io/badge/Streamlit-393939?style=flat-square&logo=streamlit&logoColor=white)
![React](https://img.shields.io/badge/React-393939?style=flat-square&logo=react&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-393939?style=flat-square&logo=typescript&logoColor=white)
![ONNX Runtime](https://img.shields.io/badge/ONNX_Runtime-Web-393939?style=flat-square&logo=onnx&logoColor=white)

**[Voir la démo](https://retail.abde.live/?lang=fr#demo)** · **[Essayer avec une vidéo](https://retail.abde.live/?lang=fr#live)** · **[Installer](#installation)** · **[Mesures et limites](docs/mesures.md)**

[English](README.md) · **Français**

</div>

## Ce que l'outil montre

Une caméra fixe suffit. L'outil suit chaque personne, compte les visites et les arrêts devant chaque rayon, puis signale ceux qui s'écartent des autres.

<div align="center">
<img src="docs/images/parcours.gif" alt="Les parcours des clients se dessinent en bleu sur la vidéo du magasin" width="100%">
<br><sub>Les 12 dernières secondes de marche de chaque personne. Magasin en images de synthèse, NVIDIA.</sub>
</div>

<br>

<table>
<tr>
<td width="50%"><img src="docs/images/rayons.jpg" alt="Quatre zones au sol, une devant chaque rayon"></td>
<td width="50%"><img src="docs/images/chaleur.jpg" alt="Carte de chaleur bleue posée sur l'image du magasin"></td>
</tr>
<tr>
<td valign="top"><b>Rayons</b><br>Les visites et les arrêts d'au moins 3 s devant chaque rayon.</td>
<td valign="top"><b>Chaleur</b><br>Là où les clients passent le plus de temps.</td>
</tr>
<tr>
<td width="50%"><img src="docs/images/votre-zone.jpg" alt="Une zone bleue avec quatre poignées, tracée par le visiteur"></td>
<td width="50%"><img src="web/public/media/app-dashboard.jpg" alt="Tableau de bord Streamlit avec trajectoires, taux d'arrêt et carte de chaleur"></td>
</tr>
<tr>
<td valign="top"><b>Votre zone</b><br>Tracez une zone sur l'image : les chiffres sont recalculés aussitôt.</td>
<td valign="top"><b>Application complète</b><br>Le tableau de bord Streamlit, pour analyser des vidéos entières, en anglais ou en français.</td>
</tr>
</table>

## Essayer sans rien installer

Sur **[retail.abde.live](https://retail.abde.live/?lang=fr)**, en français ou en anglais :

- **La démo** présente les résultats de deux vidéos publiques déjà analysées.
- **L'essai en direct** analyse un extrait ou les 30 premières secondes de votre vidéo. L'outil propose les rayons ; vous acceptez, corrigez ou refusez chacun.
- **Votre vidéo reste sur votre ordinateur.** Tout le calcul se fait dans le navigateur.

<div align="center">
<a href="https://retail.abde.live/?lang=fr#demo"><img src="docs/images/demo.png" alt="Vue Conseils de la démo : le rayon 4 est signalé comme zone froide" width="100%"></a>
</div>

> [!NOTE]
> L'essai en direct demande un ordinateur. Sur téléphone, le site renvoie à la démo.

## Installation

Python 3.11, sans carte graphique. Prévoir environ 2 Go pour les paquets et 350 Mo pour les modèles, téléchargés à la première analyse.

```powershell
git clone https://github.com/Abde03/space-retail.git
```

```powershell
cd space-retail
```

```powershell
py -3.11 -m venv $HOME\.venvs\space-retail
```

```powershell
& $HOME\.venvs\space-retail\Scripts\python.exe -m pip install -r requirements.txt
```

```powershell
& $HOME\.venvs\space-retail\Scripts\python.exe -m streamlit run app.py
```

Le tableau de bord s'ouvre sur un **magasin simulé** : on peut tout découvrir sans vidéo ni modèle. Ces données sont inventées et signalées comme telles. L'application s'ouvre en anglais : le français se choisit en haut de la barre latérale, ou avec `?lang=fr` dans l'adresse.

<details>
<summary><b>Activer la proposition automatique des rayons</b> (en option)</summary>

<br>

Télécharger `best.pt` (20,5 Mo) depuis [cheesecz/shelf-segmentation](https://huggingface.co/cheesecz/shelf-segmentation) et l'enregistrer sous `models/shelf-seg.pt`. Un fichier `.pt` peut contenir du code : l'application vérifie son empreinte et refuse tout autre fichier.

</details>

<details>
<summary><b>Pourquoi l'environnement est-il hors du projet ?</b></summary>

<br>

PyTorch dépasse la longueur de chemin maximale de Windows dans un dossier profond.

</details>

## Utilisation

1. Ouvrir **Nouvelle analyse** et choisir une vidéo.
2. **Vérifier les rayons trouvés, un par un** : accepter, refuser, renommer, changer le type, régler la largeur ou tracer une meilleure zone. L'analyse ne démarre pas tant qu'une section attend une réponse. On peut ensuite ajouter ses propres zones, sur le **sol devant le rayon**.
3. En option, ajouter une zone **Personnel**, par exemple derrière la caisse, pour ne pas compter les employés comme des clients.
4. Lancer l'analyse. Le résultat est enregistré dans `data/sessions` et s'ouvre dans le tableau de bord.
5. Un changement dans le magasin ? Filmer à nouveau avec la même caméra, reprendre les mêmes zones et ouvrir **Avant et après**. Pour chaque rayon, l'application dit si les passages et les arrêts ont vraiment changé, ou si l'écart est trop petit pour être sûr.

## Fonctionnement

**Vidéo** → **rayons proposés** → **votre accord** → **détection** → **suivi** → **visites et arrêts** → **conseils**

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
| Avant et après | Écart entre deux parts, avec une marge d'erreur | `space_retail/compare.py` |
| Interface | Streamlit, Plotly | `app.py`, `space_retail/charts.py` |

Un **arrêt** est une présence d'au moins 3 s dans un rayon (réglable). Chaque étape de l'entonnoir est un sous-ensemble de la précédente. Une trajectoire qui passe au moins la moitié de son temps dans une zone **Personnel** est exclue de tous les chiffres.

## Précision et limites

Mesurée une seule fois sur 3 minutes d'un supermarché de synthèse dont les positions exactes sont connues, en 960 pixels :

| | Vérité | Suivi simple (ByteTrack) | Space Retail |
|---|:---:|:---:|:---:|
| Trajectoires | 32 | 82 | **42** |
| S'arrêtent à un rayon | 81 % | 43 % | **57 %** |
| Fidélité des identités (IDF1) | 100 % | 37 % | **63 %** |
| Profils de rayon identiques | – | 1 sur 4 | **3 sur 4** |

La comparaison a été vérifiée sur des magasins simulés : sans aucun changement, 3 comparaisons sur 59 ont donné une fausse alerte. Avec deux vrais changements et environ 90 clients à chaque fois, elle les a trouvés dans 26 et 21 essais sur 30.

> [!IMPORTANT]
> Les totaux sont des **trajectoires, pas des clients uniques** : une personne perdue de vue peut être comptée deux fois. Les rayons proposés sont à vérifier, et les conseils sont des pistes, pas des causes prouvées.

Toutes les mesures, la méthode et les limites détaillées sont dans **[docs/mesures.md](docs/mesures.md)**.

## Développement

<details>
<summary><b>Site web</b></summary>

<br>

Le dossier `web/` contient le site (Vite, React, TypeScript). Aucun serveur Python n'est nécessaire.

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

</details>

<details>
<summary><b>Tests</b></summary>

<br>

```powershell
& $HOME\.venvs\space-retail\Scripts\python.exe -m pytest -q
```

```powershell
npm --prefix web test
```

Vérification avec les vrais modèles, sur un clip fabriqué à partir d'une photo :

```powershell
& $HOME\.venvs\space-retail\Scripts\python.exe scripts\check_models.py
```

</details>

## Vie privée

Le traitement est local. Dans la vidéo annotée, le haut de chaque silhouette détectée est flouté (au moins 40 % de sa hauteur, davantage si un bras est levé, et jusqu'à toute la silhouette si le bas de l'image coupe la personne) ; une personne non détectée ne l'est pas. Vérifier la vidéo avant de la partager. La vidéo d'origine, elle, est conservée non floutée dans `data/uploads`. Filmer des clients relève du RGPD : information, base légale et durée de conservation sont à valider avant tout usage réel.

## Licences et crédits

Le code de ce dépôt est sous licence [AGPL-3.0](LICENSE). Les vidéos de démonstration gardent leur propre licence, indiquée dans [docs/mesures.md](docs/mesures.md) et au bas du site.

Le modèle de rayons est annoncé sous licence MIT par son auteur, mais il dérive de YOLO11, donc d'Ultralytics. Ultralytics YOLO est sous AGPL-3.0, et les poids VideoMAE sont à usage non commercial. Pour un client payant, prévoir une licence Ultralytics et d'autres poids pour les actions.

**Images de cette page :** scène de synthèse tirée de [PhysicalAI-SmartSpaces](https://huggingface.co/datasets/nvidia/PhysicalAI-SmartSpaces), NVIDIA, licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), éclaircie, avec trajectoires et zones ajoutées.

<div align="center">
<br>

Réalisé par **[Abde](https://abde.live)** · [retail.abde.live](https://retail.abde.live/?lang=fr)

</div>
