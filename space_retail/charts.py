"""Plotly figures. One blue for magnitude; text always in neutral ink."""
from __future__ import annotations

import base64

import cv2
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from .compare import DOWN, FEW, UP, Change
from .lang import points, tr
from .session import CHECKOUT, ENTRANCE, SHELF, STAFF, Zone

INK, MUTED, GRID, SURFACE = "#191919", "#666666", "#e7e7e7", "#ffffff"
BLUE = "#257de0"
RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
KIND_COLOR = {SHELF: "#257de0", ENTRANCE: "#f47230", CHECKOUT: "#00b894",
              STAFF: "#8e44ad"}
KINDS = {SHELF: ("Shelf", "Rayon"), ENTRANCE: ("Entrance", "Entrée"),
         CHECKOUT: ("Checkout", "Caisse"), STAFF: ("Staff", "Personnel")}
FONT = "Source Sans Pro, Segoe UI, sans-serif"


def kind_label(kind: str) -> str:
    return tr(*KINDS[kind])


def _style(fig: go.Figure, height: int, simulated: bool = False) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=8, r=8, t=26 if simulated else 8, b=8),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, showlegend=False,
        font=dict(family=FONT, size=14, color=INK), separators=tr(".,", ", "),
        hoverlabel=dict(bgcolor=SURFACE, bordercolor=GRID, font=dict(color=INK, family=FONT)))
    if simulated:
        fig.add_annotation(text=tr("Simulated data", "Données simulées"), xref="paper", yref="paper", x=1, y=1,
                           xanchor="right", yanchor="bottom", showarrow=False,
                           font=dict(size=12, color=MUTED))
    return fig


def bars(names, values, hover, unit: str = "", simulated: bool = False,
         sort: bool = True) -> go.Figure:
    df = pd.DataFrame({"n": list(names), "v": list(values), "h": list(hover)})
    if sort:
        df = df.sort_values("v", ascending=False)
    top = max(df.v.max(), 1e-9)
    fig = go.Figure(go.Bar(
        x=df.v, y=df.n, orientation="h", width=0.55, customdata=df.h,
        marker=dict(color=BLUE, cornerradius=4), text=[f"{v:.0f}{unit}" for v in df.v],
        textposition="outside", cliponaxis=False, textfont=dict(color=INK),
        hovertemplate="<b>%{y}</b><br>%{customdata}<extra></extra>"))
    fig.update_xaxes(visible=False, range=[0, top * 1.15], fixedrange=True)
    fig.update_yaxes(autorange="reversed", ticks="", fixedrange=True, automargin=True,
                     ticksuffix="  ")
    return _style(fig, 34 + 42 * len(df), simulated)


def changes(rows: list[Change], reach: float, simulated: bool = False) -> go.Figure:
    """Difference per shelf with its plausible range. Blue once the range leaves out zero.

    The axis goes from -reach to +reach points, so that two charts can share a scale.
    """
    names = [r.name for r in rows]
    fig = go.Figure()
    fig.add_vline(x=0, line=dict(color=INK, width=1), layer="below")
    for r in rows:
        if r.verdict == FEW:
            fig.add_annotation(x=0, y=r.name, text=tr("too few people", "trop peu de clients"),
                               showarrow=False, xanchor="left", xshift=8, font=dict(color=MUTED))
            continue
        color = BLUE if r.verdict in (UP, DOWN) else "#8c8c8c"
        fig.add_scatter(x=[r.low * 100, r.high * 100], y=[r.name, r.name], mode="lines",
                        line=dict(color=color, width=3), hoverinfo="skip")
        fig.add_scatter(
            x=[r.difference * 100], y=[r.name], mode="markers",
            marker=dict(color=color, size=12),
            hovertemplate=f"<b>{r.name}</b><br>{r.before[0]}/{r.before[1]} → {r.after[0]}/{r.after[1]}"
                          "<extra></extra>")
        fig.add_annotation(x=r.difference * 100, y=r.name, text=points(r.difference), showarrow=False,
                           yshift=17, borderpad=1, bgcolor=SURFACE, font=dict(color=INK))
    fig.update_xaxes(range=[-reach, reach], gridcolor=GRID, zeroline=False, fixedrange=True, nticks=7,
                     automargin=True, tickfont=dict(color=MUTED),
                     title=dict(text=tr("Difference, in points", "Différence, en points"),
                                font=dict(color=MUTED)))
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=names[::-1],
                     range=[-0.6, len(names) - 0.4], showgrid=False, fixedrange=True, ticks="",
                     automargin=True, ticksuffix="  ")
    return _style(fig, 80 + 52 * len(names), simulated)


def occupancy(df: pd.DataFrame, simulated: bool = False) -> go.Figure:
    minutes = df.t.iloc[-1] >= 180 if len(df) else False
    x, unit = (df.t / 60, "min") if minutes else (df.t, "s")
    fig = go.Figure(go.Scatter(
        x=x, y=df.people, mode="lines", line=dict(color=BLUE, width=2),
        fill="tozeroy", fillcolor="rgba(37,125,224,0.10)",
        hovertemplate=f"%{{x:.0f}} {unit}<br>%{{y:.1f}} {tr('people', 'personnes')}<extra></extra>"))
    fig.update_xaxes(title=dict(text=f"{tr('Time', 'Temps')} ({unit})", font=dict(color=MUTED)),
                     showgrid=False, linecolor=GRID, tickfont=dict(color=MUTED), fixedrange=True,
                     automargin=True)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, rangemode="tozero",
                     tickfont=dict(color=MUTED), fixedrange=True, nticks=5, automargin=True,
                     showline=False)
    fig.update_layout(hovermode="x")
    return _style(fig, 260, simulated)


def _floor(image: np.ndarray, zones: list[Zone], height: int, wash: float,
           label_zones: bool = True) -> go.Figure:
    h, w = image.shape[:2]
    pale = cv2.addWeighted(image, 1 - wash, np.full_like(image, 255), wash, 0)
    ok, jpg = cv2.imencode(".jpg", pale, [cv2.IMWRITE_JPEG_QUALITY, 85])
    fig = go.Figure()
    fig.add_layout_image(
        source="data:image/jpeg;base64," + base64.b64encode(jpg).decode(),
        x=0, y=0, xref="x", yref="y", sizex=w, sizey=h, sizing="stretch", layer="below")
    for z in zones:
        p = z.pixels(w, h)
        fig.add_shape(type="path", path="M" + "L".join(f"{x},{y}" for x, y in p) + "Z",
                      line=dict(color=KIND_COLOR[z.kind], width=2), layer="above")
        if label_zones:
            x = float(p[:, 0].mean())  # near a side, the label grows inwards or it is cut off
            side = "left" if x < 0.12 * w else "right" if x > 0.88 * w else "center"
            x = {"left": float(p[:, 0].min()), "right": float(p[:, 0].max())}.get(side, x)
            fig.add_annotation(x=x, y=float(p[:, 1].min()), text=z.name, xanchor=side,
                               showarrow=False, yanchor="bottom", font=dict(size=13, color=INK),
                               bgcolor="rgba(255,255,255,0.85)")
    fig.update_xaxes(visible=False, range=[0, w], constrain="domain")
    fig.update_yaxes(visible=False, range=[h, 0], scaleanchor="x", constrain="domain")
    return _style(fig, height)


def heatmap(image: np.ndarray, heat: np.ndarray, zones: list[Zone],
            simulated: bool = False, height: int = 520) -> go.Figure:
    h, w = image.shape[:2]
    rows, cols = heat.shape
    fig = _floor(image, zones, height, wash=0.45)
    scale = [[0, "rgba(204,227,253,0)"], [0.04, "rgba(204,227,253,0.45)"]]
    for k, hexa in enumerate(RAMP[1:], start=1):
        r, g, b = (int(hexa[i:i + 2], 16) for i in (1, 3, 5))
        scale.append([k / (len(RAMP) - 1), f"rgba({r},{g},{b},0.85)"])
    # Square root keeps quiet areas visible next to very busy ones.
    fig.add_heatmap(
        z=np.sqrt(heat), customdata=heat * 100, x=(np.arange(cols) + .5) * w / cols,
        y=(np.arange(rows) + .5) * h / rows, colorscale=scale, zmin=0, zmax=1,
        hovertemplate=tr("%{customdata:.0f}% of the busiest spot",
                         "%{customdata:.0f} % du point le plus fréquenté") + "<extra></extra>",
        colorbar=dict(title=dict(text=tr("Time spent", "Présence"), font=dict(color=MUTED)), thickness=10, len=0.6,
                      tickvals=[0, 1], ticktext=[tr("Little", "Faible"), tr("A lot", "Forte")], outlinewidth=0,
                      tickfont=dict(color=MUTED)))
    return _style(fig, height, simulated)


def transitions(matrix: pd.DataFrame, names: dict[str, str], simulated: bool = False) -> go.Figure:
    labels = [names[i] for i in matrix.index]
    z = matrix.to_numpy()
    peak = max(int(z.max()), 1)
    text = [["" if v == 0 else str(v) for v in row] for row in z]
    fig = go.Figure(go.Heatmap(
        z=z, x=labels, y=labels, zmin=0, zmax=peak, xgap=2, ygap=2, showscale=False,
        colorscale=[[0, "#f5f6f8"], [1e-6, RAMP[0]]] +
                   [[k / (len(RAMP) - 1), c] for k, c in enumerate(RAMP) if k],
        hovertemplate="%{y} → %{x}<br>%{z} " + tr("paths", "trajectoires") + "<extra></extra>"))
    for i, row in enumerate(text):
        for j, t in enumerate(row):
            if t:
                fig.add_annotation(x=labels[j], y=labels[i], text=t, showarrow=False,
                                   font=dict(color="#ffffff" if z[i, j] > 0.5 * peak else INK))
    fig.update_xaxes(side="bottom", fixedrange=True, ticks="", automargin=True)
    fig.update_yaxes(autorange="reversed", fixedrange=True, ticks="", automargin=True,
                     ticksuffix="  ")
    return _style(fig, 420, simulated)


def zone_editor(image: np.ndarray, zones: list[Zone], proposed: Zone | None = None,
                shelf: list[list[float]] = ()) -> go.Figure:
    """Floor image that accepts box and lasso selections.

    `proposed` waits for the user's decision: dashed, next to the `shelf` it belongs to.
    """
    h, w = image.shape[:2]
    fig = _floor(image, zones + ([proposed] if proposed else []), 560, wash=0.0)
    if proposed:
        color = KIND_COLOR[proposed.kind]
        fig.layout.shapes[-1].update(line=dict(color=color, width=4, dash="dash"),
                                     fillcolor=color + "66")
    if len(shelf):
        points = "L".join(f"{x * w:.0f},{y * h:.0f}" for x, y in shelf)
        fig.add_shape(type="path", path=f"M{points}Z", layer="above",
                      line=dict(color="#ffffff", width=3), fillcolor="rgba(255,255,255,0.35)")
    # Plotly only enables selection tools when there are points to select.
    gx, gy = np.meshgrid(np.linspace(0, w, 40), np.linspace(0, h, 24))
    fig.add_scatter(x=gx.ravel(), y=gy.ravel(), mode="markers", hoverinfo="skip",
                    marker=dict(opacity=0, size=4), selected=dict(marker=dict(opacity=0)),
                    unselected=dict(marker=dict(opacity=0)))
    fig.update_layout(dragmode="select", newselection=dict(line=dict(color="#dc3c3d", width=2)))
    return fig
