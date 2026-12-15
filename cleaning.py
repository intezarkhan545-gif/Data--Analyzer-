"""Data Cleaning tab."""
import numpy as np
import pandas as pd
import streamlit as st

from utils import apply_step, read_file, sheet_names

is_num = pd.api.types.is_numeric_dtype
is_date = pd.api.types.is_datetime64_any_dtype


def fill_missing(df, columns, method, value):
    new = df.copy()
    if method == "Rows hatao":
        return new.dropna(subset=columns)
    for col in columns:
        s = new[col]
        if not s.isna().any() or s.isna().all():
            continue
        if method in ("Average", "Median") and is_num(s):
            new[col] = s.fillna(s.mean() if method == "Average" else s.median())
        elif method == "Mode (sabse common)":
            new[col] = s.fillna(s.mode().iloc[0])
        elif method in ("Zero (0)", "Apni value") and not is_date(s):
            fill = 0 if method == "Zero (0)" else value
            if is_num(s):
                number = pd.to_numeric(fill, errors="coerce")
                if pd.isna(number):
                    continue  # number column me text nahi bharenge
                fill = number
            elif isinstance(s.dtype, pd.CategoricalDtype):
                s = s.astype(object)
            new[col] = s.fillna(str(fill) if not is_num(s) else fill)
    return new


def change_type(series, target):
    text = series.astype("string").str.strip()
    if target == "Number":
        return pd.to_numeric(text.str.replace(",", "", regex=False), errors="coerce")
    if target == "Date":
        if is_date(series):
            return series
        iso = pd.to_datetime(text, format="ISO8601", errors="coerce")
        other = pd.to_datetime(text, format="mixed", dayfirst=True, errors="coerce")
        return iso.fillna(other)
    if target == "Category":
        return series.astype("category")
    return text.astype(object).where(series.notna(), np.nan)


def show_cleaning():
    df = st.session_state.df
    cols = list(df.columns)

    with st.expander("Duplicates aur extra spaces", expanded=True):
        left, right = st.columns(2)
        if left.button(f"Duplicate rows hatao ({df.duplicated().sum()})"):
            apply_step(df.drop_duplicates(), "Duplicates hata diye")
        if right.button("Extra spaces trim karo"):
            new = df.copy()
            for col in cols:
                if not is_num(new[col]) and not is_date(new[col]):
                    new[col] = new[col].map(lambda x: x.strip() if isinstance(x, str) else x)
            apply_step(new, "Extra spaces hata diye")

    with st.expander("Missing values"):
        target = st.selectbox("Kis column me?", ["Saare columns"] + cols)
        method = st.selectbox("Kya karna hai?", ["Rows hatao", "Average", "Median",
                              "Mode (sabse common)", "Zero (0)", "Apni value"])
        value = st.text_input("Apni value likhiye") if method == "Apni value" else ""
        if st.button("Missing values theek karo"):
            chosen = cols if target == "Saare columns" else [target]
            apply_step(fill_missing(df, chosen, method, value), f"Missing: {method} ({target})")

    with st.expander("Data type, rename, delete"):
        col = st.selectbox("Column chuniye", cols)
        new_type = st.selectbox("Naya data type", ["Text", "Number", "Date", "Category"])
        if st.button("Type badlo"):
            new = df.copy()
            new[col] = change_type(df[col], new_type)
            lost = int(new[col].isna().sum() - df[col].isna().sum())
            note = f" ({max(lost, 0)} values convert nahi hui, blank ho gayi)" if lost > 0 else ""
            apply_step(new, f"{col} ko {new_type} banaya{note}")

        new_name = st.text_input("Naya column naam").strip()
        if st.button("Rename karo"):
            if not new_name or new_name in cols:
                st.warning("Ek naya, alag naam likhiye.")
            else:
                apply_step(df.rename(columns={col: new_name}), f"{col} ka naam {new_name}")

        drop = st.multiselect("Delete karne wale columns", cols)
        if st.button("Columns delete karo") and drop:
            if len(drop) == len(cols):
                st.warning("Saare columns delete nahi kar sakte.")
            else:
                apply_step(df.drop(columns=drop), "Delete: " + ", ".join(drop))

    with st.expander("Sort aur filter"):
        sort_col = st.selectbox("Sort column", cols)
        order = st.radio("Order", ["Chhote se bada", "Bade se chhota"], horizontal=True)
        if st.button("Sort karo"):
            try:
                new = df.sort_values(sort_col, ascending=order == "Chhote se bada")
            except TypeError:
                new = df.sort_values(sort_col, ascending=order == "Chhote se bada",
                                     key=lambda s: s.astype(str))
            apply_step(new, f"Sort: {sort_col}")

        f_col = st.selectbox("Filter column", cols)
        s = df[f_col]
        if is_num(s) and s.notna().any():
            low = st.number_input("Kam se kam", value=float(s.min()))
            high = st.number_input("Zyada se zyada", value=float(s.max()))
            mask = s.astype(float).between(low, high)
        elif is_date(s) and s.notna().any():
            start = st.date_input("Kis date se", s.min().date())
            end = st.date_input("Kis date tak", s.max().date())
            mask = s.dt.date.between(start, end)
        else:
            text = s.astype(str)
            picked = st.multiselect("Values chuniye", sorted(text[s.notna()].unique()))
            mask = text.isin(picked) if picked else pd.Series(True, index=df.index)
        if st.button("Filter lagao"):
            if mask.any():
                apply_step(df[mask], f"Filter: {f_col}")
            else:
                st.warning("Is filter me koi row nahi mili.")

    with st.expander("Calculated column"):
        numbers = list(df.select_dtypes("number").columns)
        if not numbers:
            st.info("Pehle kisi column ko Number type me badliye.")
        else:
            name = st.text_input("Naye column ka naam").strip()
            a = st.selectbox("Pehla column", numbers)
            op = st.selectbox("Operation", ["+", "-", "*", "/"])
            b = st.selectbox("Doosra column", ["(Fixed number)"] + numbers)
            fixed = st.number_input("Fixed number", value=1.0) if b == "(Fixed number)" else None
            if st.button("Column banao"):
                if not name or name in cols:
                    st.warning("Ek naya, alag naam likhiye.")
                else:
                    other = fixed if b == "(Fixed number)" else df[b]
                    ops = {"+": "add", "-": "sub", "*": "mul", "/": "div"}
                    new = df.copy()
                    new[name] = getattr(df[a], ops[op])(other).replace([np.inf, -np.inf], np.nan)
                    apply_step(new, f"Naya column: {name}")

    with st.expander("Do files merge karo"):
        file = st.file_uploader("Doosri file", type=["csv", "xlsx"], key="second")
        if file:
            try:
                sheet = None
                if file.name.lower().endswith(".xlsx"):
                    sheet = st.selectbox("Doosri file ki sheet", sheet_names(file))
                other = read_file(file, sheet)
                other.columns = other.columns.astype(str)
            except Exception as error:
                st.error(f"File nahi padh paaye: {error}")
                return
            common = [c for c in cols if c in other.columns]
            if not common:
                st.warning("Dono files me koi same naam wala column nahi hai.")
                return
            key = st.selectbox("Common column", common)
            how = st.selectbox("Merge type", ["left", "inner", "outer"],
                               help="left: pehli file ki saari rows. inner: sirf match. outer: sab.")
            if st.button("Merge karo"):
                try:
                    merged = df.merge(other, on=key, how=how, suffixes=("", "_2"))
                except (ValueError, pd.errors.MergeError) as error:
                    st.error(f"Merge nahi hua. Dono me '{key}' ka type same rakhiye. ({error})")
                else:
                    apply_step(merged, f"Merge on {key} ({how})")
