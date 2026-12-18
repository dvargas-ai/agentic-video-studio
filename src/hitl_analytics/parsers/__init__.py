"""Parsers del texto visible de los paneles nativos (YouTube Studio, TikTok Studio, Instagram).

Cada panel se guarda en data/raw/<fecha>/ tal como se leyó (texto con '|' como separador de líneas).
Los parsers convierten ese texto en métricas con nombre, unidad y la etiqueta original del panel,
para que cualquier cifra del CSV se pueda rastrear hasta su fuente."""
