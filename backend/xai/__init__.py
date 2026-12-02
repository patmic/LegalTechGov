"""XAI · Frontera Ontológica — componente neuro-simbólico del validador MALTG.

Proponente LLM (API, sin entrenamiento) acotado por la ontología COGEP:
    hub.py     → orquestador determinista (carga encuadre .md, decide, traza)
    adapter.py → único punto de salida a la API del proveedor LLM
    verify.py  → frontera ontológica V1-V3 (código puro, sin IA, sin red)
Ver XAI_ARCHITECTURE.md en la raíz del repositorio.
"""
