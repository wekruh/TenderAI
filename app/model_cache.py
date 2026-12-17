"""One LocalModel per (base, adapter, device) for the whole Streamlit app."""
import streamlit as st

from core.models.local_model import LocalModel


@st.cache_resource(show_spinner='Model yükleniyor (ilk seferde base model indirilir, ~3 GB)…')
def get_model(base, adapter, device=None):
    return LocalModel(base, adapter, device=device).load()
