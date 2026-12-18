# Orquestación: dos agentes y un director

```
 Director (humano)        Codex (GPT-6.2 Sol)          Claude Code (Opus 5.5)              Plataformas
 ─────────────────        ───────────────────          ──────────────────────              ───────────
 idea ───────────────────► mejora el guion
                           (¿se entiende sin contexto?)
 graba la voz ◄──────────── guion final
 (ElevenLabs) ───────────► procesa el audio,
                           crea la carpeta del episodio
                           (guion.txt, voz, episodio.md)
 «comencemos con el N» ──────────────────────────────► lee la carpeta, ASR y lip-sync,
                                                       escribe epNNN.py (escena por código),
                                                       auditorías automáticas
 ◄──────────────────────────────────────────────────── 1. láminas de cada plano
 aprueba / corrige ──────────────────────────────────► corrige
 ◄──────────────────────────────────────────────────── 2. render final 720 × 1280 + montaje
 aprueba ────────────────────────────────────────────► programa YouTube, Instagram, TikTok ──► publicación
                                                                                               │
 datos ◄──────────────────────── este repositorio: ingesta, validación, SQLite ◄───────────────┘
```

## Contrato entre agentes: la carpeta del episodio

Los agentes no comparten memoria. Se coordinan **a través de archivos**, con un formato fijo que define `INSTRUCCIONES.md` en el proyecto de producción:

| Archivo | Quién lo escribe | Contenido |
|---|---|---|
| `guion.txt` | Codex | texto final de la voz |
| `audio/voz.mp3` | director (ElevenLabs) → Codex | locución |
| `episodio.md` | Codex | planos, reparto, looks, utilería y **una animación por plano**: un identificador del catálogo, `ADAPTAR:` o `NUEVA:` |
| `palabras.json` | Claude (ASR) | tiempos por palabra |
| `plan.json`, `epNNN.py` | Claude | plan de planos y script de la escena |
| `Laminas/`, `Video/` | Claude | entregas para revisión |
| `PUBLICACION.md` | Claude | textos, horarios y enlaces de cada red |

Reglas que hacen que funcione:

- **Primero el chiste, luego el catálogo.** Codex describe lo que pide el guion y después busca la animación. Si no existe, la marca como `NUEVA:` y Claude la crea. Si sirve para otros episodios, entra en el catálogo.
- **Puntos de control obligatorios.** Ningún paso se salta: láminas → final. Nada se publica sin aprobación explícita.
- **La memoria del proyecto** (documentos de contexto y notas persistentes del agente) guarda las decisiones del director. Ejemplos: «subtítulos al 70 % de la altura», «nunca dos reels seguidos en Instagram», «iluminación sin quemar». Así, una corrección se hace una vez.
- **Recursos compartidos con protocolo:** la GPU (ver [gpu/README.md](../gpu/README.md)).

## Evolución

| Fecha | Cambio | Por qué |
|---|---|---|
| 2026-12-02 | Flujo en tres entregas: láminas → preview 144p → final | Evitar renders de 2 h que luego se tiran |
| 2026-12-04 | Sistema de personajes con director por órdenes y catálogo | Episodios nuevos sin reanimar desde cero |
| 2026-12-07 | Producción rápida: EEVEE con perfil, lotes de 5, 15–25 s | De ~105 min a una media de 11–69 min de render por tanda |
| 2026-12-08 | Protocolo de GPU compartida con la segunda marca | Una sola GPU de 4 GB para dos agentes |
| 2026-12-13 | Sin preview: láminas aprobadas → final | Producir más rápido; los saltos se vigilan con auditorías |
| 2026-12-17 | Este repositorio: datos de producción, audiencia y coste | Medir lo que funciona |
