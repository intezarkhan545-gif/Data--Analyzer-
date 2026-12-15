"""Chalane ke liye: python -m streamlit run app.py"""
import pandas as pd
import streamlit as st

from cleaning import show_cleaning
from dashboard import STYLE, show_dashboard
from pivot import show_pivot
from utils import load_data, read_file, sample_data, sheet_names, to_excel

st.set_page_config(page_title="Data Analyzer", page_icon="📊", layout="wide")
st.markdown(STYLE, unsafe_allow_html=True)
st.markdown('<div class="hero"><div class="title">📊 Data Analyzer</div>'
            'Developer: Intezar Khan</div>', unsafe_allow_html=True)

with st.sidebar:
    st.header("Data")
    file = st.file_uploader("CSV ya Excel file", type=["csv", "xlsx"])
    if file:
        try:
            sheet = None
            if file.name.lower().endswith(".xlsx"):
                sheet = st.selectbox("Sheet chuniye", sheet_names(file))
            if st.button("File load karo", type="primary"):
                load_data(read_file(file, sheet), file.name)
        except Exception as error:
            st.error(f"File nahi padh paaye. Check kijiye ki file sahi hai. ({error})")
    if st.button("Sample data load karo"):
        load_data(sample_data(), "sample_sales")

if "df" not in st.session_state:
    st.info("Shuru karne ke liye left side se file upload kijiye ya sample data load kijiye.")
    st.stop()

if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))

df = st.session_state.df

with st.sidebar:
    st.header("History")
    if st.button("Undo", disabled=not st.session_state.history):
        message, st.session_state.df = st.session_state.history.pop()
        st.session_state.flash = f"Undo ho gaya: {message}"
        st.rerun()
    if st.button("Original data wapas lao"):
        load_data(st.session_state.original, st.session_state.name)
        st.rerun()
    for i, (message, _) in enumerate(st.session_state.history, 1):
        st.caption(f"{i}. {message}")

    st.header("Download")
    st.download_button("CSV download", df.to_csv(index=False).encode("utf-8-sig"),
                       "clean_data.csv", "text/csv")
    try:
        st.download_button("Excel download", to_excel(df), "clean_data.xlsx")
    except ValueError as error:
        st.warning(f"Excel nahi ban payi: {error}")

dash, preview, cleaning, pivot = st.tabs(
    ["Dashboard", "Data preview", "Data cleaning", "Pivot table"])

with dash:
    show_dashboard()

with preview:
    a, b, c, d = st.columns(4)
    a.metric("Rows", f"{len(df):,}")
    b.metric("Columns", df.shape[1])
    c.metric("Missing values", int(df.isna().sum().sum()))
    d.metric("Duplicate rows", int(df.duplicated().sum()))

    st.subheader("Data (pehli 1,000 rows)")
    st.dataframe(df.head(1000))

    st.subheader("Column types")
    st.dataframe(pd.DataFrame({
        "Column": df.columns,
        "Type": df.dtypes.astype(str).values,
        "Missing": df.isna().sum().values,
        "Unique": df.nunique().values,
    }), hide_index=True)

    st.subheader("Summary statistics")
    if df.empty:
        st.info("Data khali hai. Undo dabaiye.")
    else:
        st.dataframe(df.describe(include="all").astype(str).replace("nan", ""))

with cleaning:
    show_cleaning()

with pivot:
    show_pivot()
