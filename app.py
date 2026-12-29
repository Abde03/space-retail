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
from space_retail.insights import MIN_SAMPLE, MIN_SHELVES, generate, pct, profiles, secs
from space_retail.reach import REACH, REACH_LOW
from space_retail.session import (DATA_DIR, SHELF, Session, Zone, list_sessions)
from space_retail.simulate import simulate_store

st.set_page_config(page_title="Space Retail Behaviour Analysis", page_icon="🛒", layout="wide")

DEMO = "demo"
STAGES = {"detected": "Clients détectés", "visited": "Passés devant un rayon",
          "stopped": "Arrêtés à un rayon", "interacted": "Interaction avec un produit",
          "checkout": "Passés en caisse"}
KIND_HELP = ("Personnel : l'espace réservé aux employés, par exemple derrière la caisse. Une "
             "personne qui y passe au moins la moitié de son temps n'est pas comptée comme client.")
ACTIONS = {TAKE: "Prise de produit", INSPECT: "Inspection", RETURN: "Produit reposé",
           REACH: "Main tendue", REACH_LOW: "Penché vers le bas"}
PLOT = dict(width="stretch", theme=None, config={"displayModeBar": False})


def saved_at(path: str | None) -> int:
    """Changes when the session is saved again, so that no cached copy outlives it."""
    return max(f.stat().st_mtime_ns for f in Path(path).iterdir()) if path else 0


@st.cache_data(show_spinner="Chargement de l'analyse")
def _load(key: str, path: str | None, version: int) -> Session:
    return simulate_store() if key == DEMO else Session.load(Path(path))


def load(key: str, path: str | None) -> Session:
    return _load(key, path, saved_at(path))


@st.cache_data(show_spinner=False)
def _analysis(key: str, path: str | None, stop_s: float, version: int) -> Analysis:
    return Analysis(load(key, path), stop_s)


def analysis(key: str, path: str | None, stop_s: float) -> Analysis:
    return _analysis(key, path, stop_s, saved_at(path))


def session_label(key: str, paths: dict) -> str:
    return "Magasin simulé (démo)" if key == DEMO else load(key, str(paths[key])).name


# ------------------------------------------------------------------ dashboard
def dashboard() -> None:
    paths = list_sessions()
    keys = [DEMO, *paths]
    with st.sidebar:
        wanted = st.session_state.pop("open_session", None)
        if wanted in keys:
            st.session_state["session_key"] = wanted
        key = st.selectbox("Analyse", keys, key="session_key",
                           format_func=lambda k: session_label(k, paths))
        stop_s = st.slider("Durée minimale d'un arrêt (s)", 1, 15, 3,
                           help="Une présence plus courte dans un rayon compte comme un passage.")
    path = str(paths[key]) if key in paths else None
    a = analysis(key, path, float(stop_s))
    s = a.session

    st.title(s.name)
    if s.simulated:
        st.info("**Données simulées.** Ces clients sont inventés pour montrer le tableau de bord. "
                "Aucun chiffre ne vient d'un vrai magasin.")
    if a.n_tracks == 0 and a.n_staff:
        st.warning(f"Aucun client : toutes les personnes suivies ({a.n_staff}) sont dans une zone "
                   "du personnel. Vérifiez que cette zone ne couvre pas l'espace des clients.")
        if s.video:
            st.video(str(s.video))
        return
    if a.n_tracks == 0:
        st.warning("Aucun client suivi dans cette vidéo. Vérifiez que des personnes entières "
                   "y sont visibles, puis relancez avec une résolution d'analyse plus élevée.")
        if s.video:
            st.video(str(s.video))
        return
    if a.n_tracks < MIN_SAMPLE:
        st.warning(f"Seulement {a.n_tracks} trajectoire(s) : les pourcentages sont indicatifs "
                   "et aucune recommandation n'est générée.")

    funnel = a.funnel()
    stopped = dict(funnel)["stopped"]
    shelf_stops = a.stops[a.stops.zone_id.isin([z.id for z in a.shelves])]
    cols = st.columns(4)
    cols[0].metric("Trajectoires", a.n_tracks,
                   help="Une personne perdue de vue plus de 30 s compte deux fois.")
    cols[1].metric("S'arrêtent à un rayon", pct(stopped / a.n_tracks))
    cols[2].metric("Arrêt médian", secs(shelf_stops.dwell.median()) if len(shelf_stops) else "–")
    if a.checkouts:
        cols[3].metric("Vont jusqu'à la caisse", pct(funnel[-1][1] / a.n_tracks),
                       help="Dernière étape de l'entonnoir.")
    if a.n_staff:
        st.caption(f"Personnel exclu de tous les chiffres : {a.n_staff} trajectoire(s).")

    names = ["Trafic", "Temps de pause", "Parcours client", "Interactions", "Recommandations"]
    tabs = st.tabs(names + (["Vidéo annotée"] if s.video else []))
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
            st.caption("Le haut de chaque silhouette détectée est flouté. Une personne manquée par "
                       "la détection ne l'est pas : vérifiez la vidéo avant de la partager. "
                       "En vert, un geste vers un rayon.")
            st.video(str(s.video))


def traffic(a: Analysis) -> None:
    s = a.session
    st.subheader("Où les clients passent du temps")
    st.plotly_chart(charts.heatmap(s.background, a.heatmap(), s.zones, s.simulated),
                    key="heat", **PLOT)
    if s.zones and not s.simulated and a.outside_share() > 0.15:
        st.warning(f"{pct(a.outside_share())} de la présence est hors zone. Si des clients se "
                   "tiennent devant un rayon hors des contours, refaites des zones plus larges.")
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Visiteurs par rayon")
        z = a.zone_stats
        if len(z):
            st.plotly_chart(charts.bars(
                z.name, z.visitors, [f"{pct(v)} des trajectoires" for v in z.visit_share],
                simulated=s.simulated), key="visitors", **PLOT)
        else:
            st.write("Aucun rayon défini.")
    with right:
        st.subheader("Affluence dans le temps")
        st.plotly_chart(charts.occupancy(a.occupancy(), s.simulated), key="occ", **PLOT)


def dwell(a: Analysis) -> None:
    z = a.zone_stats
    if z.empty:
        st.write("Aucun rayon défini.")
        return
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Durée médiane d'un arrêt (s)")
        st.plotly_chart(charts.bars(z.name, z.median_stop,
                                    [f"{n} clients arrêtés" for n in z.stoppers],
                                    simulated=a.session.simulated), key="median", **PLOT)
    with right:
        st.subheader("Part des visiteurs qui s'arrêtent")
        st.plotly_chart(charts.bars(z.name, z.stop_rate * 100,
                                    [f"{s} sur {v} visiteurs"
                                     for s, v in zip(z.stoppers, z.visitors)],
                                    unit=" %", simulated=a.session.simulated), key="rate", **PLOT)
    st.subheader("Détail par rayon")
    table = pd.DataFrame({
        "Rayon": z.name, "Visiteurs": z.visitors, "Arrêtés": z.stoppers,
        "Taux d'arrêt": z.stop_rate.map(pct), "Arrêt médian": z.median_stop.map(secs),
        "Temps total": z.total_dwell.map(secs)})
    st.dataframe(table, hide_index=True, width="stretch")
    st.download_button("Télécharger en CSV", z.drop(columns="zone_id").to_csv(index=False),
                       "rayons.csv", "text/csv")


def journey(a: Analysis, funnel: list) -> None:
    sim = a.session.simulated
    st.subheader("Entonnoir de conversion")
    st.plotly_chart(charts.bars([STAGES[k] for k, _ in funnel], [n for _, n in funnel],
                                [f"{pct(n / a.n_tracks)} des clients détectés" for _, n in funnel],
                                simulated=sim, sort=False), key="funnel", **PLOT)
    st.caption("La vidéo montre un passage en caisse, pas un achat confirmé."
               if a.checkouts else "Ajoutez une zone de caisse pour mesurer la dernière étape.")
    paths = a.journeys()
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("D'un rayon à l'autre")
        st.caption("En ligne, le rayon de départ. En colonne, le rayon où le client "
                   "s'arrête ensuite.")
        if a.transitions().to_numpy().sum():
            st.plotly_chart(charts.transitions(a.transitions(),
                                               {k: z.name for k, z in a.zones.items()}, sim),
                            key="moves", **PLOT)
        else:
            st.write("Aucun client ne s'est arrêté à deux rayons.")
    with right:
        st.subheader("Parcours les plus fréquents")
        top = Counter(paths).most_common(8)
        st.dataframe(pd.DataFrame(
            [(" → ".join(a.zones[i].name for i in p), n) for p, n in top],
            columns=["Arrêts successifs", "Clients"]), hide_index=True, width="stretch")


def interactions(a: Analysis) -> None:
    s = a.session
    if not s.actions_analysed:
        st.write("La reconnaissance des actions n'a pas été activée pour cette analyse.")
        return
    if s.extra.get("method") == REACH:
        st.info("**À lire comme un minimum.** L'application repère les bras tendus vers un rayon "
                "et les clients qui se penchent, main vers le bas. Lors de nos essais, elle en a "
                "manqué une partie, surtout quand le corps cache la main ou que le client baisse "
                "le bras en restant droit. Un geste ne dit pas si un produit a été pris. Il "
                "n'entre donc pas dans l'entonnoir.")
    elif not s.simulated:
        st.warning("**Expérimental, peu fiable.** Lors de notre essai sur une vraie vidéo de "
                   "magasin, ce modèle a manqué tous les gestes visibles. Ses résultats sont donc "
                   "exclus de l'entonnoir et des recommandations.")
    if a.interactions.empty:
        st.write("Aucune interaction reconnue avec une confiance suffisante.")
        return
    left, right = st.columns(2, gap="large")
    z = a.zone_stats
    with left:
        st.subheader("Clients arrêtés qui interagissent")
        st.plotly_chart(charts.bars(z.name, z.interaction_rate * 100,
                                    [f"{i} sur {n} clients arrêtés"
                                     for i, n in zip(z.interacting, z.stoppers)],
                                    unit=" %", simulated=s.simulated), key="inter", **PLOT)
    with right:
        st.subheader("Actions reconnues")
        counts = a.interactions.action.value_counts()
        st.plotly_chart(charts.bars(
            [ACTIONS[k] for k in counts.index], counts,
            [f"Confiance moyenne : {pct(a.interactions[a.interactions.action == k].score.mean())}"
             for k in counts.index], simulated=s.simulated), key="actions", **PLOT)
    with st.expander("Toutes les actions"):
        d = a.interactions.sort_values("t_start")
        st.dataframe(pd.DataFrame({
            "Moment (s)": d.t_start.round(1), "Client": d.track_id,
            "Rayon": d.zone_id.map({k: z.name for k, z in a.zones.items()}),
            "Action": d.action.map(ACTIONS), "Confiance": d.score.map(pct)}),
            hide_index=True, width="stretch")


def recommendations(a: Analysis) -> None:
    st.subheader("Profil des rayons")
    found = profiles(a)
    if found:
        st.table(pd.DataFrame({"Rayon": [p.name for p in found],
                               "Profil": [f"**{p.label}**" for p in found],
                               "Chiffres": [p.evidence for p in found]}).set_index("Rayon"))
        st.caption("Chaque rayon est comparé à la médiane de ce magasin. « Dans la moyenne » veut "
                   "dire qu'aucun écart net n'apparaît avec ce nombre de clients.")
    else:
        st.write(f"Pas assez de données : il faut au moins {MIN_SAMPLE} trajectoires "
                 f"et {MIN_SHELVES} rayons.")

    st.subheader("Pistes")
    items = generate(a)
    if not items:
        st.write(f"Pas assez de données : il faut au moins {MIN_SAMPLE} trajectoires et deux "
                 "rayons, ou aucun écart notable n'a été trouvé.")
        return
    badge = {"alert": ("À surveiller", ":material/warning:", "orange"),
             "opportunity": ("Opportunité", ":material/lightbulb:", "blue"),
             "strength": ("Point fort", ":material/check_circle:", "green")}
    for i in items:
        with st.container(border=True):
            label, icon, color = badge[i.kind]
            st.badge(label, icon=icon, color=color)
            st.markdown(f"**{i.title}**  \n{i.evidence}")
            st.markdown(f"**Piste :** {i.advice}")
    st.caption("Règles fixes comparant chaque rayon à la médiane du magasin. "
               "Ce sont des pistes à tester, pas des liens de cause à effet.")


# --------------------------------------------------------------- new analysis
def save_upload(upload) -> Path:
    folder = DATA_DIR / "uploads"
    folder.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^A-Za-z0-9]+", "-", Path(upload.name).stem)[:20]
    path = folder / f"{stem}-{upload.size}{Path(upload.name).suffix.lower()}"
    if not path.exists() or path.stat().st_size != upload.size:
        path.write_bytes(upload.getbuffer())
    return path


@st.cache_data(show_spinner="Lecture de la vidéo")
def video_facts(path: str):
    from space_retail import pipeline
    return pipeline.probe(Path(path)), pipeline.background(Path(path))


@st.cache_resource(show_spinner=False)
def shelf_model():
    return shelves.load_model()


DEPTHS = {"Étroite": 0.10, "Normale": shelves.REACH_OUT, "Large": 0.32}


def find_sections(video: Path) -> None:
    """Look for the shelves once per video and queue them for the user's approval."""
    st.session_state["review"] = None
    if not shelves.available():
        return
    try:
        with st.spinner("Recherche des rayons dans l'image"):
            found = shelves.find_sections(video, shelf_model())
    except ValueError as e:
        st.error(str(e))
        return
    if found:
        st.session_state["review"] = {"shelves": found, "queue": list(range(len(found))),
                                      "refused": set()}
    else:
        st.warning("Aucun rayon repéré. Dessinez les zones à la main.")


def next_id(zones: list[Zone]) -> str:
    used = [int(z.id[1:]) for z in zones if re.fullmatch(r"z\d+", z.id)]
    return f"z{max(used, default=0) + 1}"


def free_name(kind: str, zones: list[Zone]) -> str:
    names, n = {z.name for z in zones}, 1
    while f"{charts.KIND_LABEL[kind]} {n}" in names:
        n += 1
    return f"{charts.KIND_LABEL[kind]} {n}"


def proposal(review: dict, i: int, depth: float) -> list[list[float]] | None:
    """Floor in front of shelf i. A refused shelf leaves its floor to its neighbours."""
    kept = [k for k in range(len(review["shelves"])) if k not in review["refused"]]
    return shelves.floor_in_front([review["shelves"][k] for k in kept], depth)[kept.index(i)]


def retitle(i: int, zones: list[Zone]) -> None:
    """Follow the new type, unless the user already chose a name."""
    if re.fullmatch(rf"({'|'.join(charts.KIND_LABEL.values())}) \d+",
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
        st.markdown(f"**Section {total - len(review['queue']) + 1} sur {total} : est-ce correct ?**")
        st.caption("En blanc, l'étagère repérée. En couleur, le sol où un client sera compté.")
        zone.name = st.text_input("Nom", zone.name, key=f"review-name-{i}").strip()
        st.selectbox("Type", list(charts.KIND_LABEL), format_func=charts.KIND_LABEL.get,
                     key=f"review-kind-{i}", help=KIND_HELP, on_change=retitle, args=(i, zones))
        st.select_slider("Largeur de la zone", list(DEPTHS), "Normale", key=f"review-depth-{i}",
                         help="Réduisez-la si elle déborde sur l'entrée, la caisse ou un autre "
                              "rayon. Ou tracez la bonne zone sur l'image : elle la remplace.")
        if drawn:
            st.caption("Votre tracé remplace la zone proposée.")
        elif not floor:
            st.caption("Trop peu de sol à cette largeur : élargissez ou tracez la zone.")
        problem = ("Donnez un nom à la zone." if not zone.name else
                   "Ce nom est déjà utilisé." if zone.name in {z.name for z in zones} else None)
        if problem:
            st.error(problem)
        if st.button("Accepter", type="primary", icon=":material/check:", width="stretch",
                      disabled=bool(problem) or not (drawn or floor)):
            close(True)
        if st.button("Refuser", icon=":material/close:", width="stretch"):
            close(False)
        if len(review["queue"]) > 1 and st.button(
                "Tout accepter sans vérifier", type="tertiary",
                help="Vous pourrez encore renommer ou supprimer les zones."):
            for k in review["queue"]:
                polygon = proposal(review, k, DEPTHS["Normale"])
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
        st.toast("Ce nom est vide ou déjà utilisé.")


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
    st.title("Nouvelle analyse")
    st.subheader("1. Vidéo")
    upload = st.file_uploader("Vidéo d'une caméra fixe", type=["mp4", "mov", "avi", "mkv"])
    if not upload:
        st.caption("La vidéo reste sur cet ordinateur. Assurez-vous d'avoir le droit de filmer "
                   "et d'analyser les personnes visibles.")
        return
    video = save_upload(upload)
    try:
        info, image = video_facts(str(video))
    except ValueError as e:
        st.error(str(e))
        return
    st.caption(f"{info.width} × {info.height}, {info.fps:.0f} images/s, {info.duration:.0f} s")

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
        st.write(f"L'application a repéré **{len(review['shelves'])} sections**. Vérifiez-les une par "
                 "une : rien n'est compté sans votre accord. Vous pourrez ensuite en ajouter, par "
                 "exemple la caisse, l'entrée ou le personnel.")
    else:
        st.write("Pour ajouter une zone, dessinez sur le **sol, là où se tient le client**, et non sur "
                 "les étagères. Le lasso, dans la barre d'outils de l'image, suit la perspective.")
        if not shelves.available():
            st.caption(f"Pour repérer les rayons automatiquement, enregistrez `best.pt` "
                       f"([source]({shelves.SOURCE})) sous `models/{shelves.WEIGHTS.name}`.")
    paths = list_sessions()
    if paths and not zones:
        source = st.selectbox("Reprendre les zones d'une analyse de la même caméra", [None, *paths],
                              format_func=lambda k: "Non" if k is None else session_label(k, paths))
        if source:
            st.session_state["zones"] = list(load(source, str(paths[source])).zones)
            st.session_state["review"] = None
            st.rerun()
    zone, shelf, floor = None, [], None
    if queue:
        i = queue[0]
        kind = st.session_state.get(f"review-kind-{i}", SHELF)
        floor = proposal(review, i, DEPTHS[st.session_state.get(f"review-depth-{i}", "Normale")])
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
                name = st.text_input("Nom de la zone", placeholder="Boissons")
                kind = st.selectbox("Type", list(charts.KIND_LABEL), format_func=charts.KIND_LABEL.get,
                                    help=KIND_HELP)
                if st.form_submit_button("Ajouter la zone", width="stretch"):
                    if polygon is None:
                        st.error("Tracez d'abord une zone sur l'image.")
                    elif not name.strip():
                        st.error("Donnez un nom à la zone.")
                    elif name.strip() in {z.name for z in zones}:
                        st.error("Ce nom est déjà utilisé.")
                    else:
                        zones.append(Zone(next_id(zones), name.strip(), kind, polygon))
                        st.session_state["editor"] += 1  # new key clears the selection
                        st.rerun()
        for i, z in enumerate(zones):
            c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
            key = f"name-{st.session_state['editor']}-{z.id}"
            c1.text_input(f"Nom ({charts.KIND_LABEL[z.kind].lower()})", z.name, key=key,
                          on_change=rename_zone, args=(z, zones, key))
            if c2.button("", icon=":material/delete:", key=f"del-{z.id}", help=f"Supprimer {z.name}"):
                zones.pop(i)
                st.session_state["editor"] += 1
                st.rerun()

    st.subheader("3. Analyse")
    c1, c2, c3 = st.columns(3, gap="large")
    label = c1.text_input("Nom de l'analyse", Path(upload.name).stem)
    seconds = c2.number_input("Durée à analyser (s)", 5, max(5, int(info.duration) + 1),
                              min(max(5, int(info.duration) + 1), 120),
                              help="Sans carte graphique, commencez par un court extrait.")
    imgsz = c3.selectbox("Résolution d'analyse", [480, 640, 960], index=2,
                         help="960 distingue mieux les personnes et leurs arrêts, surtout les plus lointaines. "
                              "640 est plus rapide, pratique pour un essai.")
    methods = {"reach": "Bras tendus et clients penchés (pose)",
               "videomae": "VideoMAE (expérimental, peu fiable)", None: "Aucun"}
    method = st.selectbox("Gestes à rechercher", list(methods), format_func=methods.get)
    has_shelf = any(z.kind == SHELF for z in zones)
    if queue:
        st.caption(f"Encore {len(queue)} section(s) à accepter ou refuser avant de lancer l'analyse.")
    elif not has_shelf:
        st.caption("Ajoutez au moins un rayon pour lancer l'analyse.")
    if st.button("Lancer l'analyse", type="primary", disabled=bool(queue) or not has_shelf):
        from space_retail.pipeline import analyse
        bar = st.progress(0.0, "Chargement de YOLO")
        try:
            result = analyse(video, zones, label.strip() or "Vidéo", method=method,
                             max_seconds=float(seconds), imgsz=imgsz,
                             progress=lambda p, m: bar.progress(min(p, 1.0), m))
        except Exception as e:  # shown to the user; the traceback stays in the terminal
            st.error(f"L'analyse a échoué : {e}")
            raise
        st.session_state["open_session"] = result.path.name
        st.switch_page(DASHBOARD)


DASHBOARD = st.Page(dashboard, title="Tableau de bord", icon=":material/insights:", default=True)
st.navigation([DASHBOARD,
               st.Page(new_analysis, title="Nouvelle analyse", icon=":material/videocam:",
                       url_path="nouvelle")]).run()
