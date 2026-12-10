"""Reusable native Streamlit design components and theme-aware ECharts."""
from __future__ import annotations

from typing import Iterable
import pandas as pd
import streamlit as st


def page_header(title: str, subtitle: str, icon: str):
    st.title(title, icon=icon, anchor=False)
    if subtitle:
        st.caption(subtitle)


def section_title(title: str, caption: str | None = None, icon: str | None = None):
    st.header(title, icon=icon, anchor=False)
    if caption:
        st.caption(caption)


def metric_grid(metrics: Iterable[tuple[str, str | int | float, str | None]]):
    with st.grid("auto", min_column_width=155, gap="small"):
        for label, value, help_text in metrics:
            st.metric(label, value, help=help_text, border=True, height="stretch")


def show_table(data, *, alt: str, height: int | str = "content", hide_index: bool = True):
    frame = data if isinstance(data, pd.DataFrame) else pd.DataFrame(data)
    if frame.empty:
        st.info("No rows match these filters.", icon=":material/info:")
        return
    st.dataframe(frame, width="stretch", height=height, hide_index=hide_index, alt=alt)


def render_bar(frame, category: str, measure: str, *, alt: str, horizontal: bool = False,
               percent: bool = False, key: str | None = None, zoom: bool = False,
               height: int | str | None = None):
    raw = pd.DataFrame(frame)
    if raw.empty or category not in raw.columns or measure not in raw.columns:
        st.info("No records match these filters.", icon=":material/info:")
        return
    data = raw[[category, measure]].copy()
    data[category] = data[category].astype(str)
    x_axis = {"type": "value"} if horizontal else {"type": "category", "axisLabel": {"interval": 0, "rotate": 0}}
    y_axis = {"type": "category", "axisLabel": {"width": 140, "overflow": "truncate"}} if horizontal else {"type": "value"}
    series = {"type": "bar", "barMaxWidth": 48,
              "encode": {"x": measure if horizontal else category,
                         "y": category if horizontal else measure}}
    option = {"aria": {"enabled": True}, "tooltip": {"trigger": "axis"},
              "dataset": {"source": data}, "grid": {"left": 18 if not horizontal else 12,
                  "right": 24, "bottom": 20, "containLabel": True},
              "xAxis": x_axis, "yAxis": y_axis, "series": [series]}
    if percent:
        value_axis = option["xAxis"] if horizontal else option["yAxis"]
        value_axis["axisLabel"] = {"formatter": "{value}%"}
    if zoom and len(data) > 8:
        option["dataZoom"] = [{"type": "inside"}, {"type": "slider", "height": 18}]
    st.echarts_chart(option, width="stretch", height=height or (360 if horizontal else "content"),
                     key=key, alt=alt)


def render_multi_bar(frame, category: str, measures: list[str], *, labels: dict[str, str] | None = None,
                     alt: str, key: str | None = None):
    raw = pd.DataFrame(frame)
    if raw.empty or category not in raw.columns or not measures or not all(m in raw.columns for m in measures):
        st.info("No records match these filters.", icon=":material/info:")
        return
    data = raw[[category, *measures]].copy()
    data[category] = data[category].astype(str)
    names = labels or {m: m.replace("_", " ").title() for m in measures}
    option = {"aria": {"enabled": True}, "legend": {"top": 4}, "tooltip": {"trigger": "axis"},
        "dataset": {"source": data}, "grid": {"left": 16, "right": 20, "bottom": 22, "containLabel": True},
        "xAxis": {"type": "category", "axisLabel": {"interval": 0}}, "yAxis": {"type": "value"},
        "series": [{"type": "bar", "name": names.get(m, m), "encode": {"x": category, "y": m},
                    "barMaxWidth": 38} for m in measures]}
    st.echarts_chart(option, width="stretch", alt=alt, key=key)


def render_donut(frame, category: str, measure: str, *, alt: str, key: str | None = None,
                 height: int = 360):
    raw = pd.DataFrame(frame)
    if raw.empty or category not in raw.columns or measure not in raw.columns:
        st.info("No records match these filters.", icon=":material/info:")
        return
    data = raw[[category, measure]].copy()
    data[category] = data[category].astype(str)
    option = {"aria": {"enabled": True}, "tooltip": {"trigger": "item"},
        "legend": {"orient": "vertical", "left": "left", "type": "scroll"},
        "dataset": {"source": data}, "series": [{"type": "pie", "radius": ["44%", "72%"],
          "center": ["62%", "52%"], "encode": {"itemName": category, "value": measure},
          "label": {"show": True, "formatter": "{b}: {d}%"}, "emphasis": {"focus": "self"}}]}
    st.echarts_chart(option, width="stretch", height=height, alt=alt, key=key)


def render_line(frame, x: str, y: str, *, alt: str, key: str | None = None,
                height: int | str = "content"):
    raw = pd.DataFrame(frame)
    if raw.empty or x not in raw.columns or y not in raw.columns:
        st.info("No records match these filters.", icon=":material/info:")
        return
    data = raw[[x, y]].copy()
    data[x] = data[x].astype(str)
    option = {"aria": {"enabled": True}, "tooltip": {"trigger": "axis"},
        "dataset": {"source": data}, "grid": {"left": 18, "right": 20, "bottom": 24, "containLabel": True},
        "xAxis": {"type": "category"}, "yAxis": {"type": "value"},
        "series": [{"type": "line", "smooth": True, "showSymbol": True,
                    "encode": {"x": x, "y": y}, "areaStyle": {"opacity": 0.12}}]}
    st.echarts_chart(option, width="stretch", height=height, alt=alt, key=key)


def render_pr_curves(evaluations: dict):
    columns = {}
    max_len = max((len(m.get("precision_recall_curve", {}).get("recall", []))
                   for m in evaluations.values()), default=0)
    if not max_len:
        st.info("No precision-recall curve is available yet.")
        return
    data = {}
    for name, result in evaluations.items():
        curve = result.get("precision_recall_curve", {})
        recall, precision = curve.get("recall", []), curve.get("precision", [])
        size = min(max_len, len(recall), len(precision))
        data[f"Recall · {name}"] = recall[:size] + [None] * (max_len-size)
        data[f"Precision · {name}"] = precision[:size] + [None] * (max_len-size)
    data["point"] = list(range(max_len))
    frame = pd.DataFrame(data)
    series = [{"type": "line", "name": name,
               "encode": {"x": f"Recall · {name}", "y": f"Precision · {name}"},
               "showSymbol": False, "connectNulls": False} for name in evaluations]
    option = {"aria": {"enabled": True}, "legend": {"top": 4}, "tooltip": {"trigger": "axis"},
        "dataset": {"source": frame}, "xAxis": {"type": "value", "name": "Recall", "min": 0, "max": 1},
        "yAxis": {"type": "value", "name": "Precision", "min": 0, "max": 1},
        "series": series, "grid": {"left": 48, "right": 24, "bottom": 40, "containLabel": True}}
    st.echarts_chart(option, width="stretch", height=380,
                     alt="Precision-recall curves compare the placement classifiers.")
