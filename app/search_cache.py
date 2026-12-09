"""Load the retriever (embedding model, Chroma, BM25 data) once per app process."""
import streamlit as st


@st.cache_resource(show_spinner='Arama modeli yükleniyor…')
def get_search():
    from core.retrieval.search import Search
    return Search()
