"""One LocalModel per (base, adapter, device) for the whole Streamlit app."""
import streamlit as st

from core.models.local_model import LocalModel, NF4LocalModel


@st.cache_resource(max_entries=1, show_spinner='Model yükleniyor (ilk seferde base model indirilir, ~3 GB)…')
def get_model(base, adapter, device=None, quantized=False):
    loader = NF4LocalModel if quantized else LocalModel
    return loader(base, adapter, device=device).load()
