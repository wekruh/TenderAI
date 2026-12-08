# Teknik mimari
```mermaid
flowchart LR
 TED --> Raw[Ham ilanlar] --> DB[(SQLite)]
 PDF[PDF / Word] --> Ingest[Sayfa bazlı ingestion] --> Chunks[İki chunk stratejisi] --> V[(Vektör deposu)]
 Chunks --> BM25
 V --> Hybrid[Hibrit retrieval] --> Rerank[Cross encoder] --> Context[Parent context] --> LLM
 BM25 --> Hybrid
 DB --> Decision[Karar motoru] --> Growth[Senaryo]
 LLM --> UI[Streamlit]
 Growth --> UI
```
Bu hedef mimaridir; mevcut olan SQLite DDL, TED toplayıcı ve sınırlı karar motorudur. Dış belge talimatları güvenilmeyen içeriktir; erişim kontrolleri ve gizli veri politikası gerekir.
