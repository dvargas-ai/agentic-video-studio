# Registro de decisiones

Formato breve: contexto → decisión → consecuencia.

### D1 · Escenas por código, no animación a mano
**Contexto:** un solo humano, con poco tiempo, y un agente que escribe código muy rápido.
**Decisión:** cada episodio es un script de Python que construye la escena en Blender con una librería propia de personajes (director por órdenes y catálogo de acciones).
**Consecuencia:** un episodio nuevo reutiliza el 90 % del trabajo, y los errores visuales se pueden auditar por código. A cambio, la calidad depende de lo que el catálogo sepa hacer, y lo nuevo hay que programarlo.

### D2 · Puntos de control humanos obligatorios
**Contexto:** los agentes cometen errores que una persona ve al instante: manos dentro de cuerpos, chistes que no se entienden.
**Decisión:** láminas → final, con aprobación explícita en cada paso, y nada se publica sin el visto bueno del director.
**Consecuencia:** ~16 mensajes del director por video. Se ahorra en renders tirados.

### D3 · EEVEE con perfil en vez de Cycles
**Contexto:** con Cycles, el render final tardaba ~105 min por video (4,7–9 s por fotograma). Era inviable producir varios videos al día.
**Decisión:** `perfil_eevee.py` compensa lo que EEVEE hace peor (pelo, rebote de luz y brillo).
**Consecuencia:** ~1–3 s por fotograma y una media de 11–69 min de render por tanda, con una pérdida visual aceptada por el director.

### D4 · Quitar la preview de 144p
**Contexto:** la preview añadía ~30 min y una ronda de espera por video, y el ritmo de producción subió a varios videos al día.
**Decisión (2026-12-13):** láminas aprobadas → final directamente.
**Consecuencia:** un paso menos por video. Lo que solo se ve en movimiento (parpadeos, saltos) lo vigilan `comprobar.py` y la revisión del render final.

### D5 · Los agentes se coordinan por archivos, no por conversación
**Contexto:** Claude y Codex no comparten memoria ni estado.
**Decisión:** un contrato fijo por carpeta de episodio (`INSTRUCCIONES.md`) y un protocolo escrito para la GPU.
**Consecuencia:** cualquiera de los dos puede retomar un episodio. Lo que no está en un archivo, no existe.

### D6 · Datos: procedencia en cada fila y NULL antes que inventar
**Contexto:** los paneles redondean, cambian de diseño y llegan con retraso.
**Decisión:** captura cruda inmutable, parsers probados con textos reales, `source_ref` en cada fila, ventanas sin interpolar e importación idempotente.
**Consecuencia:** cualquier cifra se puede auditar. A cambio, hay menos cortes de ventana de los que habría «rellenando».

### D7 · Coste: repartir planes fijos por uso equivalente en API
**Contexto:** con planes de tarifa fija, el coste marginal de un video es cero hasta topar el límite.
**Decisión:** dar tres cifras separadas (lo pagado y prorrateado, el equivalente en API y la luz estimada) y ponderar el uso por su precio API, no por tokens en bruto.
**Consecuencia:** el coste por video se puede comparar entre tandas y la cifra es provisional hasta que cierra cada periodo de facturación.
