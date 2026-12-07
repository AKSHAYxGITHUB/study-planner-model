"""Shared Altair chart builders.

One module so every chart in the app reads as the same system: the same
categorical palette in a fixed order, recessive gridlines, tooltips on every
mark, and direct value labels on every bar so a value never depends on hue.
"""
from __future__ import annotations

import altair as alt
import pandas as pd

from .config import (C_AQUA, C_BLUE, C_MAGENTA, C_ORANGE, C_YELLOW, CANVAS, GRID,
                     INK, INK2, MUTED, S_CRITICAL, S_GOOD, S_WARNING, SEQ_BLUE,
                     SERIES, SURFACE)

FONT = "Geist, 'Segoe UI', system-ui, -apple-system, sans-serif"
AXIS_INK = MUTED
GRID_LINE = GRID
TITLE_INK = INK
TRACK = "#2a2927"
SUBJECT_COLORS = {"Mathematics": C_BLUE, "Physics": C_ORANGE, "Chemistry": C_AQUA,
                  "Computer Science": C_YELLOW, "English": C_MAGENTA}
STATUS_COLORS = {"On track": S_GOOD, "Borderline": S_WARNING, "At risk": S_CRITICAL,
                 "Pass": C_BLUE, "Fail": S_CRITICAL}


def props(title: str, height: int) -> dict:
    """Only pass a title when there is one - an empty title still reserves space."""
    return {"title": title, "height": height} if title else {"height": height}


def style(chart: alt.Chart) -> alt.Chart:
    """Apply the shared chrome. Only ever called on a top-level chart."""
    return (chart
            # transparent, so a chart sits on whatever panel surface holds it
            .configure(background="transparent")
            .configure_view(stroke=None)
            .configure_axis(labelColor=AXIS_INK, titleColor=AXIS_INK, labelFont=FONT,
                            titleFont=FONT, labelFontSize=11, titleFontSize=11,
                            labelFontWeight=400, gridColor=GRID_LINE, gridWidth=1,
                            domain=False, ticks=False, titleFontWeight=400,
                            labelPadding=8, titlePadding=10)
            .configure_legend(labelColor=INK2, titleColor=AXIS_INK, labelFont=FONT,
                              titleFont=FONT, labelFontSize=11.5, titleFontSize=11,
                              symbolType="square", symbolSize=64, symbolStrokeWidth=0,
                              orient="bottom", direction="horizontal", offset=14,
                              labelFontWeight=400, columnPadding=10)
            .configure_title(font=FONT, fontSize=13, fontWeight=500,
                             color=TITLE_INK, anchor="start", offset=12)
            .configure_text(font=FONT, color=INK, fontWeight=500))


def _scale(domain: list[str], mapping: dict[str, str] | None = None) -> alt.Scale:
    if mapping:
        rng = [mapping.get(d, SERIES[i % len(SERIES)]) for i, d in enumerate(domain)]
    else:
        rng = [SERIES[i % len(SERIES)] for i in range(len(domain))]
    return alt.Scale(domain=domain, range=rng)


def ranked_bars(df: pd.DataFrame, value: str, label: str, *, title: str = "",
                color: str = C_BLUE, value_title: str = "", height: int = 260,
                fmt: str = ".0f", color_field: str | None = None,
                color_map: dict[str, str] | None = None) -> alt.Chart:
    """Horizontal bars, sorted, with a direct value label on every bar."""
    order = df.sort_values(value, ascending=False)[label].tolist()
    enc_color = alt.value(color)
    if color_field:
        domain = sorted(df[color_field].unique().tolist())
        # a legend that repeats the axis labels is noise, so drop it in that case
        leg = None if color_field == label else alt.Legend(title=None)
        enc_color = alt.Color(f"{color_field}:N", scale=_scale(domain, color_map),
                              legend=leg)
    base = alt.Chart(df).encode(
        y=alt.Y(f"{label}:N", sort=order, title=None),
        x=alt.X(f"{value}:Q", title=value_title or None),
        tooltip=[alt.Tooltip(f"{label}:N", title=label.replace("_", " ").title()),
                 alt.Tooltip(f"{value}:Q", title=value_title or value, format=fmt)])
    bars = base.mark_bar(cornerRadiusEnd=3, height=14).encode(color=enc_color)
    text = base.mark_text(align="left", dx=6, fontSize=11, color=INK2).encode(
        text=alt.Text(f"{value}:Q", format=fmt))
    return (bars + text).properties(**props(title, height))


def columns(df: pd.DataFrame, cat: str, value: str, *, title: str = "",
            color: str = C_BLUE, height: int = 260, fmt: str = ".0f",
            sort: list | None = None, rule: float | None = None,
            rule_label: str = "", color_field: str | None = None,
            color_map: dict[str, str] | None = None) -> alt.Chart:
    """Vertical bars with direct labels, plus an optional reference rule."""
    base = alt.Chart(df).encode(
        x=alt.X(f"{cat}:N", sort=sort, title=None,
                axis=alt.Axis(labelAngle=0, labelLimit=120)),
        y=alt.Y(f"{value}:Q", title=None),
        tooltip=[alt.Tooltip(f"{cat}:N"), alt.Tooltip(f"{value}:Q", format=fmt)])
    if color_field:
        domain = sort or sorted(df[color_field].unique().tolist())
        enc_color = alt.Color(f"{color_field}:N", scale=_scale(domain, color_map),
                              legend=None)
    else:
        enc_color = alt.value(color)
    bars = base.mark_bar(cornerRadiusEnd=3, size=30).encode(color=enc_color)
    text = base.mark_text(dy=-8, fontSize=11, color=INK2).encode(
        text=alt.Text(f"{value}:Q", format=fmt))
    layers = [bars, text]
    if rule is not None:
        # a reference line is context, not data: neutral ink, never a series hue
        rdf = pd.DataFrame({"v": [rule], "lab": [rule_label]})
        layers.append(alt.Chart(rdf).mark_rule(
            color=INK2, strokeDash=[4, 4], size=1.25).encode(y="v:Q"))
        layers.append(alt.Chart(rdf).mark_text(
            align="right", dy=-7, dx=-2, fontSize=10, color=INK2
        ).encode(y="v:Q", text="lab:N", x=alt.value(10_000)))
    return alt.layer(*layers).properties(**props(title, height))


def trend(df: pd.DataFrame, x: str, y: str, *, series: str | None = None,
          title: str = "", height: int = 260, x_title: str = "", y_title: str = "",
          color_map: dict[str, str] | None = None, x_type: str = "Q") -> alt.Chart:
    """Line with visible markers and a hover tooltip on every point."""
    enc = {"x": alt.X(f"{x}:{x_type}", title=x_title or None),
           "y": alt.Y(f"{y}:Q", title=y_title or None, scale=alt.Scale(zero=False))}
    tips = [alt.Tooltip(f"{x}:{x_type}", title=x_title or x),
            alt.Tooltip(f"{y}:Q", title=y_title or y, format=".1f")]
    if series:
        domain = sorted(df[series].unique().tolist())
        enc["color"] = alt.Color(f"{series}:N", scale=_scale(domain, color_map),
                                 legend=alt.Legend(title=None))
        tips.insert(0, alt.Tooltip(f"{series}:N", title=series))
    base = alt.Chart(df).encode(**enc, tooltip=tips)
    line = base.mark_line(strokeWidth=2, point=False)
    pts = base.mark_point(size=70, filled=True, stroke=SURFACE, strokeWidth=2)
    return (line + pts).properties(**props(title, height))


def heatmap(df: pd.DataFrame, x: str, y: str, value: str, *, title: str = "",
            height: int = 300, fmt: str = ".0f", domain: tuple = (0, 100),
            extra_tooltip: list[str] | None = None, x_sort: list | None = None,
            y_sort: list | None = None) -> alt.Chart:
    """Sequential one-hue heatmap with the value printed in every cell."""
    tips = [alt.Tooltip(f"{t}:N") for t in (extra_tooltip or [])]
    tips += [alt.Tooltip(f"{y}:N"), alt.Tooltip(f"{x}:N"),
             alt.Tooltip(f"{value}:Q", format=fmt)]
    base = alt.Chart(df).encode(
        x=alt.X(f"{x}:N", title=None, sort=x_sort,
                axis=alt.Axis(labelAngle=0, labelLimit=140)),
        y=alt.Y(f"{y}:N", title=None, sort=y_sort),
        tooltip=tips)
    cells = base.mark_rect(stroke=SURFACE, strokeWidth=2).encode(
        color=alt.Color(f"{value}:Q", title=None,
                        scale=alt.Scale(range=SEQ_BLUE, domain=list(domain)),
                        legend=alt.Legend(orient="right", gradientLength=140)))
    # label colour flips on the dark end of the ramp so text stays readable
    labels = base.mark_text(fontSize=10).encode(
        text=alt.Text(f"{value}:Q", format=fmt),
        # the ramp lightens with value, so flip the label ink at the bright end
        color=alt.condition(alt.datum[value] > (domain[0] + domain[1]) * 0.6,
                            alt.value(CANVAS), alt.value(INK)))
    return (cells + labels).properties(**props(title, height))


def donut(df: pd.DataFrame, cat: str, value: str, *, title: str = "",
          height: int = 260, color_map: dict[str, str] | None = None) -> alt.Chart:
    domain = df[cat].tolist()
    return alt.Chart(df).mark_arc(innerRadius=74, stroke=SURFACE, strokeWidth=2).encode(
        theta=alt.Theta(f"{value}:Q", stack=True),
        color=alt.Color(f"{cat}:N", scale=_scale(domain, color_map),
                        legend=alt.Legend(title=None)),
        tooltip=[alt.Tooltip(f"{cat}:N"), alt.Tooltip(f"{value}:Q", format=".0f")]
    ).properties(**props(title, height))


def scatter(df: pd.DataFrame, x: str, y: str, *, series: str | None = None,
            title: str = "", height: int = 300, x_title: str = "", y_title: str = "",
            tooltip: list[str] | None = None, color_map: dict[str, str] | None = None,
            rule_y: float | None = None, rule_label: str = "") -> alt.Chart:
    enc = {"x": alt.X(f"{x}:Q", title=x_title or x, scale=alt.Scale(zero=False)),
           "y": alt.Y(f"{y}:Q", title=y_title or y, scale=alt.Scale(zero=False))}
    if series:
        domain = sorted(df[series].unique().tolist())
        enc["color"] = alt.Color(f"{series}:N", scale=_scale(domain, color_map),
                                 legend=alt.Legend(title=None))
    tips = [alt.Tooltip(f"{c}:N" if df[c].dtype == object else f"{c}:Q",
                        format="" if df[c].dtype == object else ".1f")
            for c in (tooltip or [x, y])]
    pts = alt.Chart(df).mark_point(size=80, filled=True, stroke=SURFACE,
                                   strokeWidth=1.2, opacity=0.9).encode(**enc, tooltip=tips)
    if rule_y is None:
        return pts.properties(**props(title, height))
    rdf = pd.DataFrame({"v": [rule_y]})
    rule = alt.Chart(rdf).mark_rule(color=MUTED, strokeDash=[4, 3]).encode(y="v:Q")
    label = alt.Chart(rdf).mark_text(align="left", dy=-6, dx=4, fontSize=10,
                                     color=INK2).encode(y="v:Q", text=alt.value(rule_label))
    return (pts + rule + label).properties(**props(title, height))


def stacked_area(df: pd.DataFrame, x: str, y: str, series: str, *, title: str = "",
                 height: int = 280, color_map: dict[str, str] | None = None,
                 x_title: str = "", y_title: str = "") -> alt.Chart:
    domain = sorted(df[series].unique().tolist())
    return alt.Chart(df).mark_area(line={"strokeWidth": 1}, opacity=0.9).encode(
        x=alt.X(f"{x}:Q", title=x_title or None),
        y=alt.Y(f"{y}:Q", title=y_title or None, stack=True),
        color=alt.Color(f"{series}:N", scale=_scale(domain, color_map),
                        legend=alt.Legend(title=None)),
        tooltip=[alt.Tooltip(f"{series}:N"), alt.Tooltip(f"{x}:Q"),
                 alt.Tooltip(f"{y}:Q", format=".1f")]
    ).properties(**props(title, height))


def gauge_bar(value: float, target: float, *, label: str = "", height: int = 70,
              domain: tuple = (0, 100)) -> alt.Chart:
    """A single horizontal progress bar with a target marker."""
    df = pd.DataFrame({"v": [value], "lab": [label]})
    track = alt.Chart(pd.DataFrame({"v": [domain[1]]})).mark_bar(
        color=TRACK, cornerRadius=3, height=12).encode(
        x=alt.X("v:Q", title=None, scale=alt.Scale(domain=list(domain))))
    bar = alt.Chart(df).mark_bar(color=C_BLUE, cornerRadiusEnd=3, height=12).encode(
        x=alt.X("v:Q", scale=alt.Scale(domain=list(domain))),
        tooltip=[alt.Tooltip("v:Q", title=label or "value", format=".1f")])
    tdf = pd.DataFrame({"t": [target]})
    marker = alt.Chart(tdf).mark_rule(color=INK, size=2).encode(x="t:Q")
    tlabel = alt.Chart(tdf).mark_text(dy=-16, fontSize=10, color=INK2).encode(
        x="t:Q", text=alt.value(f"target {target:g}"))
    return (track + bar + marker + tlabel).properties(height=height)
