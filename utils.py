"""Data load karna, sample data, Undo aur helper functions."""
import io

import numpy as np
import pandas as pd
import streamlit as st


def read_file(file, sheet=None):
    file.seek(0)
    if file.name.lower().endswith(".csv"):
        try:
            return pd.read_csv(file, encoding="utf-8-sig")
        except UnicodeDecodeError:
            file.seek(0)
            return pd.read_csv(file, encoding="latin1")
    return pd.read_excel(file, sheet_name=sheet)


def sheet_names(file):
    file.seek(0)
    return pd.ExcelFile(file).sheet_names


def sample_data(n=500):
    rng = np.random.default_rng(42)
    cities = {"Delhi": "North", "Lucknow": "North", "Mumbai": "West",
              "Pune": "West", "Chennai": "South", "Kolkata": "East"}
    products = {"Laptop": ("Electronics", 45000), "Mobile": ("Electronics", 15000),
                "Chair": ("Furniture", 2500), "Table": ("Furniture", 5000),
                "Notebook": ("Stationery", 60), "Pen": ("Stationery", 15)}
    city = rng.choice(list(cities), n)
    product = rng.choice(list(products), n)
    qty = rng.integers(1, 20, n)
    price = np.array([products[p][1] for p in product])
    df = pd.DataFrame({
        "Date": pd.Timestamp("2025-01-01") + pd.to_timedelta(rng.integers(0, 700, n), unit="D"),
        "Region": [cities[c] for c in city],
        "City": city,
        "Category": [products[p][0] for p in product],
        "Product": product,
        "Quantity": qty,
        "Unit Price": price,
        "Sales": qty * price,
        "Profit": (qty * price * rng.uniform(0.05, 0.3, n)).round(2),
    })
    # Cleaning practice ke liye jaan-boojh kar kuch gandagi
    df.loc[rng.choice(n, 20, replace=False), "Profit"] = np.nan
    df.loc[rng.choice(n, 15, replace=False), "City"] += "  "
    return pd.concat([df, df.sample(10, random_state=1)], ignore_index=True)


def load_data(df, name):
    if df.empty:
        st.error("Is file/sheet me koi data nahi hai. Dusri file ya sheet chuniye.")
        return
    df.columns = df.columns.astype(str)
    st.session_state.df = df
    st.session_state.original = df.copy()
    st.session_state.history = []
    st.session_state.name = name


def apply_step(new_df, message):
    """Naya data save karo aur purana Undo ke liye rakho."""
    st.session_state.history.append((message, st.session_state.df))
    st.session_state.history = st.session_state.history[-20:]
    st.session_state.df = new_df
    st.session_state.flash = message
    st.rerun()


def to_excel(df):
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Data")
    return buffer.getvalue()
