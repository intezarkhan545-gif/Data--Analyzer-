"""Pivot Table tab."""
import io

import pandas as pd
import streamlit as st
from openpyxl.styles import Font, PatternFill

FUNCS = {"Sum": "sum", "Count": "count", "Average": "mean",
         "Min": "min", "Max": "max", "% of Total": "sum"}


def add_date_parts(df):
    """Har date column se Month, Quarter aur Year ke column banao."""
    data = df.copy()
    for col in df.select_dtypes(include=["datetime", "datetimetz"]).columns:
        for part, freq in (("Month", "M"), ("Quarter", "Q"), ("Year", "Y")):
            text = df[col].dt.to_period(freq).astype(str)
            data[f"{col} ({part})"] = text.where(df[col].notna())
    return data


def encode(series):
    """Values ko sahi order wale number codes me badlo."""
    codes, uniques = pd.factorize(series, sort=True, use_na_sentinel=False)
    return codes, ["(blank)" if pd.isna(u) else str(u) for u in uniques]


def build_pivot(data, rows, cols, value, how, subtotals=True):
    func = FUNCS[how]
    keys = [f"r{i}" for i in range(len(rows))]
    work = pd.DataFrame(index=data.index)
    labels, col_labels = {}, []
    for key, name in zip(keys, rows):
        work[key], labels[key] = encode(data[name])
    if cols:
        source = data[cols[0]] if len(cols) == 1 else data[cols].astype(object).fillna("(blank)").astype(str).agg(" | ".join, axis=1)
        work["c"], col_labels = encode(source)
    work["v"] = data[value] if func == "count" else data[value].astype(float)

    def summarise(level):
        group = keys[:level]
        if group:
            total = work.groupby(group)["v"].agg(func)
            if not cols:
                return total.to_frame("total").reset_index()
            table = work.groupby(group + ["c"])["v"].agg(func).unstack("c")
            table["total"] = total
            return table.reset_index()
        table = work.groupby("c")["v"].agg(func).to_frame().T if cols else pd.DataFrame(index=[0])
        table["total"] = work["v"].agg(func)
        return table.reset_index(drop=True)

    # level 0 = Grand Total, beech wale level = Subtotal
    levels = list(range(len(keys), 0, -1)) if subtotals else [len(keys)]
    parts = []
    for level in levels + [0]:
        part = summarise(level)
        for i, key in enumerate(keys):
            part[f"flag{i}"] = 0 if i < level else int(i == level)
            if i >= level:
                part[key] = -1
        part["level"] = level
        parts.append(part)
    table = pd.concat(parts, ignore_index=True)
    order = [x for i, key in enumerate(keys) for x in (f"flag{i}", key)]
    table = table.sort_values(order, ignore_index=True)

    out = pd.DataFrame(index=table.index)
    for i, (key, name) in enumerate(zip(keys, rows)):
        out[name] = [
            labels[key][int(code)] if i < level
            else ("Grand Total" if level == 0 else "Total") if i == level
            else ""
            for code, level in zip(table[key], table["level"])
        ]

    value_cols = []

    def add_value(label, series):
        while label in out.columns:
            label += " "
        out[label] = series
        value_cols.append(label)

    for code, label in enumerate(col_labels):
        add_value(label, table[code])
    add_value("Grand Total" if cols else f"{how} of {value}", table["total"])

    if func in ("sum", "count"):
        out[value_cols] = out[value_cols].fillna(0)
    if how == "% of Total":
        out[value_cols] = out[value_cols] / work["v"].sum() * 100
    return out, value_cols, table["level"] < len(rows)


def heat_colors(out, heat_cols, is_total):
    """Har data cell ka halka se gehra neela rang."""
    values = out.loc[~is_total, heat_cols].astype(float)
    low, high = values.min().min(), values.max().max()
    colors = {}
    for col in heat_cols:
        for i, number in values[col].dropna().items():
            ratio = (number - low) / (high - low) if high > low else 0.5
            colors[(i, col)] = f"{int(255 - 160 * ratio):02X}{int(255 - 100 * ratio):02X}FF"
    return colors


def pivot_excel(out, value_cols, is_total, colors, number_format):
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        out.to_excel(writer, index=False, sheet_name="Pivot")
        sheet = writer.sheets["Pivot"]
        for i in out.index:
            for n, name in enumerate(out.columns, 1):
                cell = sheet.cell(row=i + 2, column=n)
                color = "E0E0E0" if is_total[i] else colors.get((i, name))
                if color:
                    cell.fill = PatternFill("solid", fgColor=color)
                if is_total[i]:
                    cell.font = Font(bold=True)
                if name in value_cols:
                    cell.number_format = number_format
        for column in sheet.columns:
            sheet.column_dimensions[column[0].column_letter].width = 18
    return buffer.getvalue()


def show_pivot():
    data = add_date_parts(st.session_state.df)
    if data.empty:
        st.info("Data khali hai. Undo dabaiye.")
        return
    names = list(data.columns)

    with st.expander("Filters (optional)"):
        for col in st.multiselect("Kin columns par filter lagana hai?", names, key="pv_filters"):
            text = data[col].astype(object).fillna("(blank)").astype(str)
            picked = st.multiselect(f"{col} ki values", sorted(text.unique()), key=f"pv_f_{col}")
            if picked:
                data = data[text.isin(picked)]

    rows = st.multiselect("Rows", names, key="pv_rows")
    cols = st.multiselect("Columns (optional)", [n for n in names if n not in rows], key="pv_cols")
    numbers = list(data.select_dtypes("number").columns)
    default = names.index("Sales" if "Sales" in numbers else numbers[0]) if numbers else 0
    value = st.selectbox("Values", names, index=default, key="pv_value")
    how = st.selectbox("Calculation", list(FUNCS), key="pv_how")
    left, right = st.columns(2)
    subtotals = left.checkbox("Subtotals", True, key="pv_sub")
    heatmap = right.checkbox("Heatmap rang", True, key="pv_heat")

    if not rows:
        st.info("Pivot banane ke liye Rows me kam se kam ek column chuniye, jaise Region.")
        return
    if data.empty:
        st.warning("Filter ke baad koi row nahi bachi.")
        return
    if how != "Count" and not pd.api.types.is_numeric_dtype(data[value]):
        st.warning(f"{how} ke liye Values me number wala column chuniye, ya Count chuniye.")
        return
    if cols and len(data[cols].drop_duplicates()) > 60:
        st.warning("Columns me 60 se zyada alag values hain. Is field ko Rows me daaliye.")
        return
    if how == "% of Total" and data[value].sum() == 0:
        st.warning("Total zero hai, isliye % nahi nikal sakta.")
        return

    out, value_cols, is_total = build_pivot(data, rows, cols, value, how, subtotals)
    decimals = 0 if (out[value_cols].fillna(0) % 1 == 0).all().all() else 2
    screen_format = f"{{:,.{decimals}f}}" + ("%" if how == "% of Total" else "")
    excel_format = "#,##0" + (".00" if decimals else "") + ('"%"' if how == "% of Total" else "")

    small = out.size <= 20000
    heat_cols = value_cols[:-1] if cols else value_cols
    colors = heat_colors(out, heat_cols, is_total) if heatmap and small else {}

    def style(frame):
        css = pd.DataFrame("", index=frame.index, columns=frame.columns)
        css.loc[is_total, :] = "background-color: #E0E0E0; color: black; font-weight: bold"
        for (i, col), color in colors.items():
            css.loc[i, col] = f"background-color: #{color}; color: black"
        return css

    if small:
        styled = out.style.apply(style, axis=None).format(screen_format, subset=value_cols, na_rep="")
        st.dataframe(styled, hide_index=True)
    else:
        st.info("Pivot bahut bada hai, isliye bina rang ke dikhaya hai.")
        st.dataframe(out, hide_index=True)

    st.download_button("Pivot Excel download",
                       pivot_excel(out, value_cols, is_total, colors, excel_format), "pivot.xlsx")
