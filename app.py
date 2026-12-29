"""Streamlit dashboard. Run with: streamlit run app.py"""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import streamlit as st

from space_retail import charts, shelves
from space_retail.analytics import INSPECT, RETURN, TAKE, Analysis
from space_retail.compare import (CONFIDENCE, DOWN, FEW, STOPS, UNCLEAR, UP, VISITS, Change, compare,
                                  moved_zones, unmatched)
from space_retail.insights import MIN_SAMPLE, MIN_SHELVES, generate, profiles
from space_retail.lang import LANGUAGES, get_lang, pct, points, secs, set_lang, tr
from space_retail.reach import REACH, REACH_LOW
from space_retail.session import (DATA_DIR, SHELF, Session, Zone, list_sessions)
from space_retail.simulate import simulate_store

st.set_page_config(page_title="Space Retail Behaviour Analysis", page_icon="🛒", layout="wide")

with st.sidebar:  # first, so that every text below is in the chosen language
    set_lang(st.selectbox("Language / Langue", list(LANGUAGES), format_func=LANGUAGES.get, key="lang",
                          index=list(LANGUAGES).index("fr" if st.query_params.get("lang") == "fr"
                                                      else "en")))

DEMO, DEMO_AFTER = "demo", "demo-after"
STAGES = {"detected": tr("People detected", "Clients détectés"),
          "visited": tr("Went by a shelf", "Passés devant un rayon"),
          "stopped": tr("Stopped at a shelf", "Arrêtés à un rayon"),
          "interacted": tr("Interacted with a product", "Interaction avec un produit"),
          "checkout": tr("Went to the checkout", "Passés en caisse")}
KIND_HELP = tr("Staff: the area kept for employees, for example behind the till. Anyone who "
               "spends at least half their time there is not counted as a customer.",
               "Personnel : l'espace réservé aux employés, par exemple derrière la caisse. Une "
               "personne qui y passe au moins la moitié de son temps n'est pas comptée comme client.")
ACTIONS = {TAKE: tr("Product taken", "Prise de produit"),
           INSPECT: tr("Product inspected", "Inspection"),
           RETURN: tr("Product put back", "Produit reposé"),
           REACH: tr("Reaching out", "Main tendue"),
           REACH_LOW: tr("Bending down", "Penché vers le bas")}
PLOT = dict(width="stretch", theme=None, config={"displayModeBar": False})


def saved_at(path: str | None) -> int:
    """Changes when the session is saved again, so that no cached copy outlives it."""
    return max(f.stat().st_mtime_ns for f in Path(path).iterdir()) if path else 0


@st.cache_data(show_spinner=tr("Loading the analysis", "Chargement de l'analyse"))
def _load(key: str, path: str | None, version: int, lang: str) -> Session:
    if key in (DEMO, DEMO_AFTER):  # invented names, so they follow the language
        return simulate_store(seed=8, changed=True) if key == DEMO_AFTER else simulate_store()
    return Session.load(Path(path))


def load(key: str, path: str | None) -> Session:
    return _load(key, path, saved_at(path), get_lang())


@st.cache_data(show_spinner=False)
def _analysis(key: str, path: str | None, stop_s: float, version: int, lang: str) -> Analysis:
    return Analysis(load(key, path), stop_s)


def analysis(key: str, path: str | None, stop_s: float) -> Analysis:
    return _analysis(key, path, stop_s, saved_at(path), get_lang())


def session_label(key: str, paths: dict) -> str:
    return load(key, str(paths[key]) if key in paths else None).name


def stop_slider() -> float:
    return float(st.slider(
        tr("Shortest stop (s)", "Durée minimale d'un arrêt (s)"), 1, 15, 3,
        help=tr("A shorter time in front of a shelf counts as walking past.",
                "Une présence plus courte dans un rayon compte comme un passage.")))


# ------------------------------------------------------------------ dashboard
def dashboard() -> None:
    paths = list_sessions()
    keys = [DEMO, DEMO_AFTER, *paths]
    with st.sidebar:
        wanted = st.session_state.pop("open_session", None)
        if wanted in keys:
            st.session_state["session_key"] = wanted
        key = st.selectbox(tr("Analysis", "Analyse"), keys, key="session_key",
                           format_func=lambda k: session_label(k, paths))
        stop_s = stop_slider()
    path = str(paths[key]) if key in paths else None
    a = analysis(key, path, stop_s)
    s = a.session

    st.title(s.name)
    if s.simulated:
        st.info(tr("**Simulated data.** These customers are invented to show the dashboard. No "
                   "figure comes from a real shop.",
                   "**Données simulées.** Ces clients sont inventés pour montrer le tableau de bord. "
                   "Aucun chiffre ne vient d'un vrai magasin."))
    if a.n_tracks == 0 and a.n_staff:
        st.warning(tr(f"No customers: everyone who was followed ({a.n_staff}) is in a staff zone. "
                      "Check that this zone does not cover the customer area.",
                      f"Aucun client : toutes les personnes suivies ({a.n_staff}) sont dans une zone "
                      "du personnel. Vérifiez que cette zone ne couvre pas l'espace des clients."))
        if s.video:
            st.video(str(s.video))
        return
    if a.n_tracks == 0:
        st.warning(tr("Nobody was followed in this video. Check that whole people are visible in "
                      "it, then run it again with a higher analysis resolution.",
                      "Aucun client suivi dans cette vidéo. Vérifiez que des personnes entières "
                      "y sont visibles, puis relancez avec une résolution d'analyse plus élevée."))
        if s.video:
            st.video(str(s.video))
        return
    if a.n_tracks < MIN_SAMPLE:
        st.warning(tr(f"Only {a.n_tracks} path(s): the percentages are a rough guide and no "
                      "recommendation is made.",
                      f"Seulement {a.n_tracks} trajectoire(s) : les pourcentages sont indicatifs "
                      "et aucune recommandation n'est générée."))

    funnel = a.funnel()
    stopped = dict(funnel)["stopped"]
    shelf_stops = a.stops[a.stops.zone_id.isin([z.id for z in a.shelves])]
    cols = st.columns(4)
    cols[0].metric(tr("Paths", "Trajectoires"), a.n_tracks,
                   help=tr("Someone lost from view for more than 30 s counts twice.",
                           "Une personne perdue de vue plus de 30 s compte deux fois."))
    cols[1].metric(tr("Stop at a shelf", "S'arrêtent à un rayon"), pct(stopped / a.n_tracks))
    cols[2].metric(tr("Median stop", "Arrêt médian"), secs(shelf_stops.dwell.median()) if len(shelf_stops) else "–")
    if a.checkouts:
        cols[3].metric(tr("Go to the checkout", "Vont jusqu'à la caisse"), pct(funnel[-1][1] / a.n_tracks),
                       help=tr("Last step of the funnel.", "Dernière étape de l'entonnoir."))
    if a.n_staff:
        st.caption(tr(f"Staff left out of every figure: {a.n_staff} path(s).",
                      f"Personnel exclu de tous les chiffres : {a.n_staff} trajectoire(s)."))

    names = [tr("Traffic", "Trafic"), tr("Stops", "Temps de pause"), tr("Journeys", "Parcours client"),
             "Interactions", tr("Recommendations", "Recommandations")]
    tabs = st.tabs(names + ([tr("Annotated video", "Vidéo annotée")] if s.video else []))
    with tabs[0]:
        traffic(a)
    with tabs[1]:
        dwell(a)
    with tabs[2]:
        journey(a, funnel)
    with tabs[3]:
        interactions(a)
    with tabs[4]:
        recommendations(a)
    if s.video:
        with tabs[5]:
            st.caption(tr("The upper part of everyone detected is blurred. Someone the detection "
                          "misses is not: check the video before you share it. Green marks a "
                          "gesture towards a shelf.",
                          "Le haut de chaque silhouette détectée est flouté. Une personne manquée par "
                          "la détection ne l'est pas : vérifiez la vidéo avant de la partager. "
                          "En vert, un geste vers un rayon."))
            st.video(str(s.video))


def traffic(a: Analysis) -> None:
    s = a.session
    st.subheader(tr("Where people spend time", "Où les clients passent du temps"))
    st.plotly_chart(charts.heatmap(s.background, a.heatmap(), s.zones, s.simulated),
                    key="heat", **PLOT)
    if s.zones and not s.simulated and a.outside_share() > 0.15:
        st.warning(tr(f"{pct(a.outside_share())} of the time is spent outside every zone. If "
                      "people stand in front of a shelf but outside its outline, draw larger "
                      "zones.",
                      f"{pct(a.outside_share())} de la présence est hors zone. Si des clients se "
                      "tiennent devant un rayon hors des contours, refaites des zones plus larges."))
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader(tr("Visitors per shelf", "Visiteurs par rayon"))
        z = a.zone_stats
        if len(z):
            st.plotly_chart(charts.bars(
                z.name, z.visitors, [tr(f"{pct(v)} of paths", f"{pct(v)} des trajectoires") for v in z.visit_share],
                simulated=s.simulated), key="visitors", **PLOT)
        else:
            st.write(tr("No shelf is defined.", "Aucun rayon défini."))
    with right:
        st.subheader(tr("People over time", "Affluence dans le temps"))
        st.plotly_chart(charts.occupancy(a.occupancy(), s.simulated), key="occ", **PLOT)


def dwell(a: Analysis) -> None:
    z = a.zone_stats
    if z.empty:
        st.write(tr("No shelf is defined.", "Aucun rayon défini."))
        return
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader(tr("Median length of a stop (s)", "Durée médiane d'un arrêt (s)"))
        st.plotly_chart(charts.bars(z.name, z.median_stop,
                                    [tr(f"{n} people stopped", f"{n} clients arrêtés") for n in z.stoppers],
                                    simulated=a.session.simulated), key="median", **PLOT)
    with right:
        st.subheader(tr("Share of visitors who stop", "Part des visiteurs qui s'arrêtent"))
        st.plotly_chart(charts.bars(z.name, z.stop_rate * 100,
                                    [tr(f"{s} of {v} visitors", f"{s} sur {v} visiteurs")
                                     for s, v in zip(z.stoppers, z.visitors)],
                                    unit=tr("%", " %"), simulated=a.session.simulated), key="rate", **PLOT)
    st.subheader(tr("Details per shelf", "Détail par rayon"))
    table = pd.DataFrame({
        tr("Shelf", "Rayon"): z.name, tr("Visitors", "Visiteurs"): z.visitors, tr("Stopped", "Arrêtés"): z.stoppers,
        tr("Stop rate", "Taux d'arrêt"): z.stop_rate.map(pct), tr("Median stop", "Arrêt médian"): z.median_stop.map(secs),
        tr("Total time", "Temps total"): z.total_dwell.map(secs)})
    st.dataframe(table, hide_index=True, width="stretch")
    st.download_button(tr("Download as CSV", "Télécharger en CSV"), z.drop(columns="zone_id").to_csv(index=False),
                       tr("shelves.csv", "rayons.csv"), "text/csv")


def journey(a: Analysis, funnel: list) -> None:
    sim = a.session.simulated
    st.subheader(tr("Conversion funnel", "Entonnoir de conversion"))
    st.plotly_chart(charts.bars([STAGES[k] for k, _ in funnel], [n for _, n in funnel],
                                [tr(f"{pct(n / a.n_tracks)} of people detected",
                                    f"{pct(n / a.n_tracks)} des clients détectés") for _, n in funnel],
                                simulated=sim, sort=False), key="funnel", **PLOT)
    st.caption(tr("The video shows a trip to the checkout, not a confirmed sale.",
                  "La vidéo montre un passage en caisse, pas un achat confirmé.")
               if a.checkouts else tr("Add a checkout zone to measure the last step.",
                                      "Ajoutez une zone de caisse pour mesurer la dernière étape."))
    paths = a.journeys()
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader(tr("From one shelf to the next", "D'un rayon à l'autre"))
        st.caption(tr("Each row is the shelf they leave. Each column is the shelf where they "
                      "stop next.",
                      "En ligne, le rayon de départ. En colonne, le rayon où le client "
                      "s'arrête ensuite."))
        if a.transitions().to_numpy().sum():
            st.plotly_chart(charts.transitions(a.transitions(),
                                               {k: z.name for k, z in a.zones.items()}, sim),
                            key="moves", **PLOT)
        else:
            st.write(tr("Nobody stopped at two shelves.",
                        "Aucun client ne s'est arrêté à deux rayons."))
    with right:
        st.subheader(tr("Most common journeys", "Parcours les plus fréquents"))
        top = Counter(paths).most_common(8)
        st.dataframe(pd.DataFrame(
            [(" → ".join(a.zones[i].name for i in p), n) for p, n in top],
            columns=[tr("Stops in order", "Arrêts successifs"), tr("People", "Clients")]), hide_index=True, width="stretch")


def interactions(a: Analysis) -> None:
    s = a.session
    if not s.actions_analysed:
        st.write(tr("Gesture recognition was turned off for this analysis.",
                    "La reconnaissance des actions n'a pas été activée pour cette analyse."))
        return
    if s.extra.get("method") == REACH:
        st.info(tr("**Read this as a minimum.** The app notices arms reaching for a shelf and "
                   "people bending down with a hand low. In our tests it missed some of them, "
                   "mostly when the body hides the hand or when someone lowers an arm while "
                   "standing straight. A gesture does not say whether a product was taken, so it "
                   "is left out of the funnel.",
                   "**À lire comme un minimum.** L'application repère les bras tendus vers un rayon "
                   "et les clients qui se penchent, main vers le bas. Lors de nos essais, elle en a "
                   "manqué une partie, surtout quand le corps cache la main ou que le client baisse "
                   "le bras en restant droit. Un geste ne dit pas si un produit a été pris. Il "
                   "n'entre donc pas dans l'entonnoir."))
    elif not s.simulated:
        st.warning(tr("**Experimental, not reliable.** In our test on a real shop video, this "
                      "model missed every visible gesture. Its results are therefore left out of "
                      "the funnel and the recommendations.",
                      "**Expérimental, peu fiable.** Lors de notre essai sur une vraie vidéo de "
                      "magasin, ce modèle a manqué tous les gestes visibles. Ses résultats sont donc "
                      "exclus de l'entonnoir et des recommandations."))
    if a.interactions.empty:
        st.write(tr("No interaction was recognised with enough confidence.",
                    "Aucune interaction reconnue avec une confiance suffisante."))
        return
    left, right = st.columns(2, gap="large")
    z = a.zone_stats
    with left:
        st.subheader(tr("People who stop and interact", "Clients arrêtés qui interagissent"))
        st.plotly_chart(charts.bars(z.name, z.interaction_rate * 100,
                                    [tr(f"{i} of {n} people who stopped",
                                        f"{i} sur {n} clients arrêtés")
                                     for i, n in zip(z.interacting, z.stoppers)],
                                    unit=tr("%", " %"), simulated=s.simulated), key="inter", **PLOT)
    with right:
        st.subheader(tr("Actions recognised", "Actions reconnues"))
        counts = a.interactions.action.value_counts()
        st.plotly_chart(charts.bars(
            [ACTIONS[k] for k in counts.index], counts,
            [tr("Average confidence: "
                f"{pct(a.interactions[a.interactions.action == k].score.mean())}",
                f"Confiance moyenne : {pct(a.interactions[a.interactions.action == k].score.mean())}")
             for k in counts.index], simulated=s.simulated), key="actions", **PLOT)
    with st.expander(tr("All actions", "Toutes les actions")):
        d = a.interactions.sort_values("t_start")
        st.dataframe(pd.DataFrame({
            tr("Time (s)", "Moment (s)"): d.t_start.round(1), tr("Person", "Client"): d.track_id,
            tr("Shelf", "Rayon"): d.zone_id.map({k: z.name for k, z in a.zones.items()}),
            "Action": d.action.map(ACTIONS), tr("Confidence", "Confiance"): d.score.map(pct)}),
            hide_index=True, width="stretch")


def recommendations(a: Analysis) -> None:
    st.subheader(tr("Shelf profiles", "Profil des rayons"))
    found = profiles(a)
    if found:
        shelf = tr("Shelf", "Rayon")
        st.table(pd.DataFrame({shelf: [p.name for p in found],
                               tr("Profile", "Profil"): [f"**{p.label}**" for p in found],
                               tr("Figures", "Chiffres"): [p.evidence for p in found]}).set_index(shelf))
        st.caption(tr("Each shelf is compared with the median of this store. “Average” means "
                      "that no clear gap shows with this number of people.",
                      "Chaque rayon est comparé à la médiane de ce magasin. « Dans la moyenne » veut "
                      "dire qu'aucun écart net n'apparaît avec ce nombre de clients."))
    else:
        st.write(tr(f"Not enough data: at least {MIN_SAMPLE} paths and {MIN_SHELVES} shelves are "
                    "needed.",
                    f"Pas assez de données : il faut au moins {MIN_SAMPLE} trajectoires "
                    f"et {MIN_SHELVES} rayons."))

    st.subheader(tr("Ideas to test", "Pistes"))
    items = generate(a)
    if not items:
        st.write(tr(f"Either there is not enough data (at least {MIN_SAMPLE} paths and two "
                    "shelves are needed), or no clear gap was found.",
                    f"Pas assez de données : il faut au moins {MIN_SAMPLE} trajectoires et deux "
                    "rayons, ou aucun écart notable n'a été trouvé."))
        return
    badge = {"alert": (tr("Watch", "À surveiller"), ":material/warning:", "orange"),
             "opportunity": (tr("Opportunity", "Opportunité"), ":material/lightbulb:", "blue"),
             "strength": (tr("Strength", "Point fort"), ":material/check_circle:", "green")}
    for i in items:
        with st.container(border=True):
            label, icon, color = badge[i.kind]
            st.badge(label, icon=icon, color=color)
            st.markdown(f"**{i.title}**  \n{i.evidence}")
            st.markdown(f"**{tr('Idea:', 'Piste :')}** {i.advice}")
    st.caption(tr("Fixed rules that compare each shelf with the store median. These are ideas to "
                  "test, not proven causes.",
                  "Règles fixes comparant chaque rayon à la médiane du magasin. "
                  "Ce sont des pistes à tester, pas des liens de cause à effet."))


# --------------------------------------------------------------- new analysis
def save_upload(upload) -> Path:
    folder = DATA_DIR / "uploads"
    folder.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^A-Za-z0-9]+", "-", Path(upload.name).stem)[:20]
    path = folder / f"{stem}-{upload.size}{Path(upload.name).suffix.lower()}"
    if not path.exists() or path.stat().st_size != upload.size:
        path.write_bytes(upload.getbuffer())
    return path


@st.cache_data(show_spinner=tr("Reading the video", "Lecture de la vidéo"))
def video_facts(path: str):
    from space_retail import pipeline
    return pipeline.probe(Path(path)), pipeline.background(Path(path))


@st.cache_resource(show_spinner=False)
def shelf_model():
    return shelves.load_model()


DEPTHS = {"narrow": 0.10, "normal": shelves.REACH_OUT, "wide": 0.32}
DEPTH_LABEL = {"narrow": tr("Narrow", "Étroite"), "normal": tr("Normal", "Normale"),
               "wide": tr("Wide", "Large")}


def find_sections(video: Path) -> None:
    """Look for the shelves once per video and queue them for the user's approval."""
    st.session_state["review"] = None
    if not shelves.available():
        return
    try:
        with st.spinner(tr("Looking for shelves in the picture",
                           "Recherche des rayons dans l'image")):
            found = shelves.find_sections(video, shelf_model())
    except ValueError as e:
        st.error(str(e))
        return
    if found:
        st.session_state["review"] = {"shelves": found, "queue": list(range(len(found))),
                                      "refused": set()}
    else:
        st.warning(tr("No shelf found. Draw the zones by hand.",
                      "Aucun rayon repéré. Dessinez les zones à la main."))


def next_id(zones: list[Zone]) -> str:
    used = [int(z.id[1:]) for z in zones if re.fullmatch(r"z\d+", z.id)]
    return f"z{max(used, default=0) + 1}"


def free_name(kind: str, zones: list[Zone]) -> str:
    names, n = {z.name for z in zones}, 1
    while f"{charts.kind_label(kind)} {n}" in names:
        n += 1
    return f"{charts.kind_label(kind)} {n}"


def proposal(review: dict, i: int, depth: float) -> list[list[float]] | None:
    """Floor in front of shelf i. A refused shelf leaves its floor to its neighbours."""
    kept = [k for k in range(len(review["shelves"])) if k not in review["refused"]]
    return shelves.floor_in_front([review["shelves"][k] for k in kept], depth)[kept.index(i)]


def retitle(i: int, zones: list[Zone]) -> None:
    """Follow the new type, unless the user already chose a name."""
    automatic = "|".join(name for names in charts.KINDS.values() for name in names)
    if re.fullmatch(rf"({automatic}) \d+",
                    st.session_state[f"review-name-{i}"]):
        st.session_state[f"review-name-{i}"] = free_name(st.session_state[f"review-kind-{i}"], zones)


def review_panel(review: dict, zones: list[Zone], zone: Zone, floor: bool,
                 drawn: list[list[float]] | None) -> None:
    """Accept, correct or refuse the section waiting at the head of the queue."""
    i, total = review["queue"][0], len(review["shelves"])

    def close(accept: bool) -> None:
        if accept:
            zones.append(zone)
        else:
            review["refused"].add(i)
        review["queue"].pop(0)
        st.session_state["editor"] += 1
        st.rerun()

    with st.container(border=True):
        st.markdown(tr(f"**Section {total - len(review['queue']) + 1} of {total}: is this right?**",
                       f"**Section {total - len(review['queue']) + 1} sur {total} : est-ce correct ?**"))
        st.caption(tr("White: the shelf that was found. Colour: the floor where a person will be "
                      "counted.",
                      "En blanc, l'étagère repérée. En couleur, le sol où un client sera compté."))
        zone.name = st.text_input(tr("Name", "Nom"), zone.name, key=f"review-name-{i}").strip()
        st.selectbox("Type", list(charts.KINDS), format_func=charts.kind_label,
                     key=f"review-kind-{i}", help=KIND_HELP, on_change=retitle, args=(i, zones))
        st.select_slider(tr("Depth of the zone", "Largeur de la zone"), list(DEPTHS), "normal", key=f"review-depth-{i}",
                         format_func=DEPTH_LABEL.get,
                         help=tr("Reduce it if it spills over the entrance, the checkout or "
                                 "another shelf. Or draw the right zone on the picture: it takes "
                                 "its place.",
                                 "Réduisez-la si elle déborde sur l'entrée, la caisse ou un autre "
                                 "rayon. Ou tracez la bonne zone sur l'image : elle la remplace."))
        if drawn:
            st.caption(tr("Your drawing replaces the suggested zone.",
                          "Votre tracé remplace la zone proposée."))
        elif not floor:
            st.caption(tr("Too little floor at this depth: widen the zone or draw it.",
                          "Trop peu de sol à cette largeur : élargissez ou tracez la zone."))
        problem = (tr("Give the zone a name.", "Donnez un nom à la zone.") if not zone.name else
                   tr("This name is already used.", "Ce nom est déjà utilisé.") if zone.name in {z.name for z in zones} else None)
        if problem:
            st.error(problem)
        if st.button(tr("Accept", "Accepter"), type="primary", icon=":material/check:", width="stretch",
                      disabled=bool(problem) or not (drawn or floor)):
            close(True)
        if st.button(tr("Refuse", "Refuser"), icon=":material/close:", width="stretch"):
            close(False)
        if len(review["queue"]) > 1 and st.button(
                tr("Accept all without checking", "Tout accepter sans vérifier"), type="tertiary",
                help=tr("You can still rename or delete the zones.",
                        "Vous pourrez encore renommer ou supprimer les zones.")):
            for k in review["queue"]:
                polygon = proposal(review, k, DEPTHS["normal"])
                if polygon:
                    zones.append(Zone(next_id(zones), free_name(SHELF, zones), SHELF, polygon))
            review["queue"].clear()
            st.session_state["editor"] += 1
            st.rerun()


def rename_zone(zone: Zone, zones: list[Zone], key: str) -> None:
    name = st.session_state[key].strip()
    if name and name not in {z.name for z in zones if z is not zone}:
        zone.name = name
    else:
        st.session_state[key] = zone.name
        st.toast(tr("This name is empty or already used.", "Ce nom est vide ou déjà utilisé."))


def selected_polygon(event, width: int, height: int) -> list[list[float]] | None:
    """Turn a box or lasso selection into a normalised polygon."""
    sel = event.selection if event else None
    if not sel:
        return None
    if sel.get("lasso"):
        pts = np.array([sel["lasso"][-1]["x"], sel["lasso"][-1]["y"]], np.float32).T
        pts = cv2.approxPolyDP(pts.reshape(-1, 1, 2), 0.006 * (width + height), True)[:, 0]
    elif sel.get("box"):
        (x1, x2), (y1, y2) = sel["box"][-1]["x"], sel["box"][-1]["y"]
        pts = np.array([[x1, y1], [x2, y1], [x2, y2], [x1, y2]], np.float32)
    else:
        return None
    pts = (pts / [width, height]).clip(0, 1)
    if len(pts) < 3 or cv2.contourArea(pts.astype(np.float32)) < 1e-4:
        return None
    return pts.round(4).tolist()


def new_analysis() -> None:
    st.title(tr("New analysis", "Nouvelle analyse"))
    st.subheader(tr("1. Video", "1. Vidéo"))
    upload = st.file_uploader(tr("Video from a camera that does not move",
                                 "Vidéo d'une caméra fixe"), type=["mp4", "mov", "avi", "mkv"])
    if not upload:
        st.caption(tr("The video stays on this computer. Make sure you have the right to film "
                      "and analyse the people in it.",
                      "La vidéo reste sur cet ordinateur. Assurez-vous d'avoir le droit de filmer "
                      "et d'analyser les personnes visibles."))
        return
    video = save_upload(upload)
    try:
        info, image = video_facts(str(video))
    except ValueError as e:
        st.error(str(e))
        return
    st.caption(tr(f"{info.width} × {info.height}, {info.fps:.0f} frames/s, {info.duration:.0f} s",
                  f"{info.width} × {info.height}, {info.fps:.0f} images/s, {info.duration:.0f} s"))

    if st.session_state.get("zones_for") != str(video):
        st.session_state.update(zones_for=str(video), zones=[], editor=0)
        for key in [k for k in st.session_state if str(k).startswith("review-")]:
            del st.session_state[key]
        find_sections(video)
    zones: list[Zone] = st.session_state["zones"]
    review = st.session_state["review"]
    queue = review["queue"] if review else []

    st.subheader("2. Zones")
    if queue:
        st.write(tr(f"The app found **{len(review['shelves'])} sections**. Check them one by one: "
                    "nothing is counted without your approval. You can then add others, such as "
                    "the checkout, the entrance or the staff area.",
                    f"L'application a repéré **{len(review['shelves'])} sections**. Vérifiez-les une par "
                    "une : rien n'est compté sans votre accord. Vous pourrez ensuite en ajouter, par "
                    "exemple la caisse, l'entrée ou le personnel."))
    else:
        st.write(tr("To add a zone, draw on the **floor, where people stand**, not on the "
                    "shelves. The lasso, in the toolbar of the picture, follows the perspective.",
                    "Pour ajouter une zone, dessinez sur le **sol, là où se tient le client**, et non sur "
                    "les étagères. Le lasso, dans la barre d'outils de l'image, suit la perspective."))
        if not shelves.available():
            st.caption(tr("To find shelves automatically, save `best.pt` "
                          f"([source]({shelves.SOURCE})) as `models/{shelves.WEIGHTS.name}`.",
                          f"Pour repérer les rayons automatiquement, enregistrez `best.pt` "
                          f"([source]({shelves.SOURCE})) sous `models/{shelves.WEIGHTS.name}`."))
    paths = list_sessions()
    if paths and not zones:
        source = st.selectbox(tr("Reuse the zones of an analysis from the same camera",
                                 "Reprendre les zones d'une analyse de la même caméra"), [None, *paths],
                              format_func=lambda k: tr("No", "Non") if k is None else session_label(k, paths))
        if source:
            st.session_state["zones"] = list(load(source, str(paths[source])).zones)
            st.session_state["review"] = None
            st.rerun()
    zone, shelf, floor = None, [], None
    if queue:
        i = queue[0]
        kind = st.session_state.get(f"review-kind-{i}", SHELF)
        floor = proposal(review, i, DEPTHS[st.session_state.get(f"review-depth-{i}", "normal")])
        zone = Zone(next_id(zones), free_name(kind, zones), kind, floor or [])
        zone.name = st.session_state.get(f"review-name-{i}", zone.name)
        shelf = shelves.outline(review["shelves"][i])
    left, right = st.columns([3, 1], gap="large")
    with left:
        event = st.plotly_chart(
            charts.zone_editor(image, zones, zone if floor else None, shelf), key=f"editor-{st.session_state['editor']}",
            on_select="rerun", selection_mode=("box", "lasso"), width="stretch", theme=None,
            config={"displaylogo": False, "displayModeBar": True,
                    "modeBarButtonsToRemove": ["zoom", "pan", "zoomIn", "zoomOut",
                                               "autoScale", "resetScale", "toImage"]})
    polygon = selected_polygon(event, info.width, info.height)
    with right:
        if queue:
            if polygon:
                zone.polygon = polygon
            review_panel(review, zones, zone, bool(floor), polygon)
        else:
            with st.form("zone", clear_on_submit=True):
                name = st.text_input(tr("Name of the zone", "Nom de la zone"), placeholder=tr("Drinks",
                                                                                              "Boissons"))
                kind = st.selectbox("Type", list(charts.KINDS), format_func=charts.kind_label,
                                    help=KIND_HELP)
                if st.form_submit_button(tr("Add the zone", "Ajouter la zone"), width="stretch"):
                    if polygon is None:
                        st.error(tr("Draw a zone on the picture first.",
                                    "Tracez d'abord une zone sur l'image."))
                    elif not name.strip():
                        st.error(tr("Give the zone a name.", "Donnez un nom à la zone."))
                    elif name.strip() in {z.name for z in zones}:
                        st.error(tr("This name is already used.", "Ce nom est déjà utilisé."))
                    else:
                        zones.append(Zone(next_id(zones), name.strip(), kind, polygon))
                        st.session_state["editor"] += 1  # new key clears the selection
                        st.rerun()
        for i, z in enumerate(zones):
            c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
            key = f"name-{st.session_state['editor']}-{z.id}"
            c1.text_input(f"{tr('Name', 'Nom')} ({charts.kind_label(z.kind).lower()})", z.name, key=key,
                          on_change=rename_zone, args=(z, zones, key))
            if c2.button("", icon=":material/delete:", key=f"del-{z.id}", help=tr(f"Delete {z.name}",
                                                                                  f"Supprimer {z.name}")):
                zones.pop(i)
                st.session_state["editor"] += 1
                st.rerun()

    st.subheader(tr("3. Analysis", "3. Analyse"))
    c1, c2, c3 = st.columns(3, gap="large")
    label = c1.text_input(tr("Name of the analysis", "Nom de l'analyse"), Path(upload.name).stem)
    seconds = c2.number_input(tr("Length to analyse (s)", "Durée à analyser (s)"), 5, max(5, int(info.duration) + 1),
                              min(max(5, int(info.duration) + 1), 120),
                              help=tr("Without a graphics card, start with a short clip.",
                                      "Sans carte graphique, commencez par un court extrait."))
    imgsz = c3.selectbox(tr("Analysis resolution", "Résolution d'analyse"), [480, 640, 960], index=2,
                         help=tr("960 sees people and their stops better, above all those far "
                                 "away. 640 is faster, handy for a trial.",
                                 "960 distingue mieux les personnes et leurs arrêts, surtout les plus lointaines. "
                                 "640 est plus rapide, pratique pour un essai."))
    methods = {"reach": tr("Reaching arms and people bending down (pose)",
                           "Bras tendus et clients penchés (pose)"),
               "videomae": tr("VideoMAE (experimental, not reliable)",
                              "VideoMAE (expérimental, peu fiable)"), None: tr("None", "Aucun")}
    method = st.selectbox(tr("Gestures to look for", "Gestes à rechercher"), list(methods), format_func=methods.get)
    has_shelf = any(z.kind == SHELF for z in zones)
    if queue:
        st.caption(tr(f"{len(queue)} section(s) left to accept or refuse before you can run the "
                      "analysis.",
                      f"Encore {len(queue)} section(s) à accepter ou refuser avant de lancer l'analyse."))
    elif not has_shelf:
        st.caption(tr("Add at least one shelf to run the analysis.",
                      "Ajoutez au moins un rayon pour lancer l'analyse."))
    if st.button(tr("Run the analysis", "Lancer l'analyse"), type="primary", disabled=bool(queue) or not has_shelf):
        from space_retail.pipeline import analyse
        bar = st.progress(0.0, tr("Loading YOLO", "Chargement de YOLO"))
        try:
            result = analyse(video, zones, label.strip() or tr("Video", "Vidéo"), method=method,
                             max_seconds=float(seconds), imgsz=imgsz,
                             progress=lambda p, m: bar.progress(min(p, 1.0), m))
        except Exception as e:  # shown to the user; the traceback stays in the terminal
            st.error(tr(f"The analysis failed: {e}", f"L'analyse a échoué : {e}"))
            raise
        st.session_state["open_session"] = result.path.name
        st.switch_page(DASHBOARD)


# --------------------------------------------------------- before and after
def finding(c: Change) -> str:
    before, after = (pct(x) for x in c.shares)
    more = c.verdict == UP
    if c.metric == VISITS:
        text = (tr("more people go there", "plus de clients y passent") if more else
                tr("fewer people go there", "moins de clients y passent"))
    else:
        text = (tr("more of its visitors stop", "plus de visiteurs s'y arrêtent") if more else
                tr("fewer of its visitors stop", "moins de visiteurs s'y arrêtent"))
    return tr(f"**{c.name}: {text}.** {before} before, {after} after.",
              f"**{c.name} : {text}.** {before} avant, {after} après.")


def check_pair(before: Analysis, after: Analysis) -> None:
    """Say what makes the two analyses hard to compare."""
    a, b = before.session, after.session
    if a.simulated != b.simulated:
        st.warning(tr("One of the two is simulated. The comparison means nothing.",
                      "L'une des deux est simulée. La comparaison ne veut rien dire."))
    if (a.width, a.height) != (b.width, b.height):
        st.warning(tr("The two videos do not have the same picture size. Were they filmed by the same "
                      "camera, in the same position?",
                      "Les deux vidéos n'ont pas la même taille d'image. Viennent-elles de la même "
                      "caméra, dans la même position ?"))
    settings = [s.extra.get("imgsz") for s in (a, b)]
    if None not in settings and settings[0] != settings[1]:
        st.warning(tr("The two analyses used different resolutions, which changes how many people are "
                      "found. Run one of them again with the same resolution.",
                      "Les deux analyses n'ont pas la même résolution, ce qui change le nombre de "
                      "personnes trouvées. Relancez l'une d'elles avec la même résolution."))
    if moved := moved_zones(before, after):
        st.warning(tr(f"The zone is not in the same place in both analyses: {', '.join(moved)}. If you "
                      "did not move the shelf, reuse the zones of the first analysis.",
                      f"La zone n'est pas au même endroit dans les deux analyses : {', '.join(moved)}. "
                      "Si vous n'avez pas déplacé le rayon, reprenez les zones de la première analyse."))
    if alone := unmatched(before, after):
        st.info(tr(f"In only one of the two analyses, so not compared: {', '.join(alone)}. Shelves are "
                   "matched by name.",
                   f"Dans une seule des deux analyses, donc non comparé : {', '.join(alone)}. Les rayons "
                   "sont associés par leur nom."))


def before_after() -> None:
    st.title(tr("Before and after", "Avant et après"))
    st.write(tr("You moved a shelf or added a sign. Choose an analysis from before and one from after, "
                "filmed by the same camera, to see what really changed.",
                "Vous avez déplacé un rayon ou ajouté un panneau. Choisissez une analyse d'avant et une "
                "d'après, filmées par la même caméra, pour voir ce qui a vraiment changé."))
    paths = list_sessions()
    keys = [DEMO, DEMO_AFTER, *paths]
    left, right = st.columns(2, gap="large")
    old = left.selectbox(tr("Before", "Avant"), keys, key="compare-before",
                         format_func=lambda k: session_label(k, paths))
    new = right.selectbox(tr("After", "Après"), keys, index=1, key="compare-after",
                          format_func=lambda k: session_label(k, paths))
    with st.sidebar:
        stop_s = stop_slider()
    if old == new:
        st.info(tr("Choose two different analyses.", "Choisissez deux analyses différentes."))
        return
    before, after = (analysis(k, str(paths[k]) if k in paths else None, stop_s) for k in (old, new))
    simulated = before.session.simulated or after.session.simulated
    if {old, new} == {DEMO, DEMO_AFTER}:
        st.info(tr("**Simulated data.** In this invented store, two things changed: a sign now points to "
                   "the toiletries, and the groceries have a display at the end of the aisle. "
                   "Everything else that differs is chance.",
                   "**Données simulées.** Dans ce magasin inventé, deux choses ont changé : un panneau "
                   "indique l'hygiène, et l'épicerie a une tête de gondole. Tout autre écart est dû "
                   "au hasard."))
    check_pair(before, after)
    rows = compare(before, after)
    if not rows:
        st.warning(tr("No shelf has the same name in both analyses. Reuse the zones of the first "
                      "analysis when you make the second.",
                      "Aucun rayon ne porte le même nom dans les deux analyses. Reprenez les zones de la "
                      "première analyse quand vous faites la seconde."))
        return
    cols = st.columns(4)
    cols[0].metric(tr("Paths before", "Trajectoires avant"), before.n_tracks)
    cols[1].metric(tr("Paths after", "Trajectoires après"), after.n_tracks)

    st.subheader(tr("What changed", "Ce qui a changé"))
    clear = [c for c in rows if c.verdict in (UP, DOWN)]
    unclear, few = (sum(c.verdict == v for c in rows) for v in (UNCLEAR, FEW))
    for c in clear:
        st.markdown(finding(c))
    if not clear and unclear:
        st.markdown(tr("**No clear change.** Every difference is small enough to be chance.",
                       "**Aucun changement net.** Chaque écart est assez petit pour être dû au hasard."))
    if clear and unclear:
        st.write(tr(f"The other differences ({unclear}) are too small to be sure.",
                    f"Les autres écarts ({unclear}) sont trop petits pour être sûrs."))
    if few:
        st.write(tr(f"{few} figure(s) rest on fewer than {MIN_SAMPLE} people and are not judged.",
                    f"{few} chiffre(s) reposent sur moins de {MIN_SAMPLE} personnes et ne sont pas jugés."))

    reach = 110 * max([0.1] + [max(-c.low, c.high) for c in rows if c.verdict != FEW])
    left, right = st.columns(2, gap="large")
    for side, metric, title in (
            (left, VISITS, tr("Share of people who go there", "Part des clients qui y passent")),
            (right, STOPS, tr("Share of visitors who stop", "Part des visiteurs qui s'arrêtent"))):
        with side:
            st.subheader(title)
            st.plotly_chart(charts.changes([c for c in rows if c.metric == metric], reach, simulated),
                            key=metric, **PLOT)
    st.caption(tr("The dot is the difference measured. The line is where the real one could lie. When "
                  "the line crosses zero, chance alone could explain the difference. Blue marks a clear "
                  "change.",
                  "Le point est l'écart mesuré. Le trait montre où peut se trouver le vrai écart. Quand "
                  "le trait croise zéro, le hasard suffit à expliquer l'écart. En bleu, un changement "
                  "net."))

    verdicts = {UP: tr("Up", "En hausse"), DOWN: tr("Down", "En baisse"),
                UNCLEAR: tr("Too small to be sure", "Trop petit pour être sûr"),
                FEW: tr("Too few people", "Trop peu de clients")}
    of = tr("of", "sur")
    with st.expander(tr("All the figures", "Tous les chiffres")):
        st.dataframe(pd.DataFrame({
            tr("Shelf", "Rayon"): [c.name for c in rows],
            tr("Figure", "Chiffre"): [tr("Go there", "Y passent") if c.metric == VISITS else
                                      tr("Stop", "S'arrêtent") for c in rows],
            tr("Before", "Avant"): [f"{pct(c.shares[0])} ({c.before[0]} {of} {c.before[1]})" for c in rows],
            tr("After", "Après"): [f"{pct(c.shares[1])} ({c.after[0]} {of} {c.after[1]})" for c in rows],
            tr("Difference (points)", "Écart (points)"): [points(c.difference) for c in rows],
            tr("Could be between", "Peut être entre"): [
                "–" if c.verdict == FEW else
                tr(f"{points(c.low)} and {points(c.high)}", f"{points(c.low)} et {points(c.high)}")
                for c in rows],
            tr("Verdict", "Verdict"): [verdicts[c.verdict] for c in rows]}),
            hide_index=True, width="stretch")

    st.subheader(tr("Where people spend time", "Où les clients passent du temps"))
    left, right = st.columns(2, gap="large")
    for side, a, label in ((left, before, tr("Before", "Avant")), (right, after, tr("After", "Après"))):
        with side:
            st.markdown(f"**{label}**")
            st.plotly_chart(charts.heatmap(a.session.background, a.heatmap(), a.session.zones,
                                           a.session.simulated, height=280), key=f"heat-{label}", **PLOT)
    st.caption(tr(
        f"A change is called clear at {CONFIDENCE:.0%} confidence, for all the shelves together. That does "
        "not prove what caused it: film the same days and hours both times, and check on the pictures "
        "that the camera did not move. Someone counted twice makes the lines a little too short.",
        f"Un changement est dit net avec {CONFIDENCE * 100:.0f} % de confiance, pour tous les rayons "
        "ensemble. Cela ne prouve pas sa cause : filmez les mêmes jours et heures les deux fois, et "
        "vérifiez sur les images que la caméra n'a pas bougé. Une personne comptée deux fois rend les "
        "traits un peu trop courts."))


DASHBOARD = st.Page(dashboard, title=tr("Dashboard", "Tableau de bord"), icon=":material/insights:",
                    default=True)
st.navigation([DASHBOARD,
               st.Page(before_after, title=tr("Before and after", "Avant et après"),
                       icon=":material/compare_arrows:", url_path="compare"),
               st.Page(new_analysis, title=tr("New analysis", "Nouvelle analyse"),
                       icon=":material/videocam:", url_path="new")]).run()
