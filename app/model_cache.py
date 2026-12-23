"""One LocalModel per (base, adapter, device) for the whole Streamlit app."""
import os

import streamlit as st

from core.models.local_model import DEFAULT_ADAPTER, DEFAULT_BASE, LocalModel, NF4LocalModel


def demo_nf4():
    return os.environ.get('TENDERAI_DEMO_NF4') == '1'


@st.cache_resource(max_entries=1, show_spinner='Loading the model (the first run may download the base model, about 3 GB)…')
def get_model(base, adapter, device=None, quantized=False):
    loader = NF4LocalModel if quantized else LocalModel
    return loader(base, adapter, device=device).load()


def get_answer_model():
    if demo_nf4():
        return get_model(DEFAULT_BASE, DEFAULT_ADAPTER or None, 'cuda', True)
    return get_model(DEFAULT_BASE, None)
