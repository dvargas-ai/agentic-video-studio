# Caso de estudio: medir un estudio de video hecho con agentes

**Proyecto personal de Damián Vargas, estudiante de Ingeniería en Ciencia de Datos e IA.** Noviembre de 2026 – febrero de 2027, en curso. Cifras al 19 de diciembre de 2026.

## El problema

Quería producir videos 3D cortos para tres redes yo solo, con una laptop y poco dinero. Con agentes de IA era posible, pero quedaban tres preguntas sin respuesta:

1. ¿Cómo se mantiene la calidad cuando quien trabaja es un agente que comete errores raros?
2. ¿Cuánto cuesta de verdad cada video, si los planes son de tarifa fija?
3. ¿Qué videos funcionan, y cuánto de eso es casualidad?

## Mi papel

Soy el director: pongo las ideas, fijo las reglas, reviso cada video y decido qué se publica y qué se mide. Los agentes (Codex y Claude Code) escriben los guiones y el código, **también el de este repositorio**, bajo mis decisiones y mi revisión.

## Qué hay construido

| Parte | Resultado |
|---|---|
| Producción | Cada video es un script de Python que construye la escena en Blender. 68 videos producidos, 53 publicados |
| Calidad | Auditorías automáticas (choques entre cuerpos, saltos, contraste) antes de cada revisión humana |
| Datos | Captura → validación → SQLite → modelo estrella. 4 731 lecturas, cada una con su fuente |
| Dashboard | Power BI guardado como código, con 21 medidas DAX |
| Análisis | 19 contrastes por permutación, con corrección por comparaciones múltiples y controles |
| Predicción | Modelo con validación temporal y un pronóstico congelado para comprobarlo con videos nuevos |

## Tres decisiones que cambiaron el resultado

**1. Revisar fotos antes de renderizar.** Un render final llegó a tardar más de dos horas. Apruebo primero una lámina de cada plano, y solo entonces se gasta GPU. Pasar de Cycles a EEVEE con un perfil propio bajó el render de ~105 min por video a una media de 11 a 69 min por tanda.

**2. No inventar datos.** Los paneles redondean, se retrasan y no tienen todas las horas. Cada cifra guarda su fuente, lo que falta queda vacío y una lectura a las 30 h no se llama «24 h». El precio es tener huecos: por ellos el modelo no puede usar las primeras horas de cada video.

**3. Repartir el coste por uso real.** Con tarifa fija, un video «no cuesta nada», y eso no ayuda a decidir. Los planes se reparten según los tokens que gastó cada video, ponderados por su precio de API: **~$0,53 pagados por video**, frente a ~$13 si se pagara por token.

## Qué aprendimos de los datos

- **En YouTube, la retención es lo que más va con las vistas** (Spearman 0,82; IC 95 % de 0,60 a 0,92; n = 28).
- **Las situaciones reconocibles («Si te pasa…») y la familia destacan en YouTube**, pero no se detecta diferencia de formato en Instagram ni en TikTok.
- **Gastar más no se asocia de forma detectable con más vistas.**
- **El modelo falla en un factor de 2,4**, frente a 3,2 de decir siempre la mediana. La ventaja todavía puede ser casualidad, y así está escrito.

Como esas ideas salieron de los mismos datos, no las doy por probadas. Hay [predicciones](analisis.md#predicciones-escritas-de-antemano) y un [pronóstico](prediccion.md#pronóstico-congelado) escritos antes de conocer el resultado de los siguientes 14 videos.

## Qué no salió bien

- **La captura de los paneles sigue siendo semimanual**, y faltan muchas lecturas tempranas.
- **Formato y tema fueron casi siempre juntos**, así que aún no se puede saber cuál pesa más. Un diseño pensado desde el principio los habría mezclado.
- **La exclusión automática de la GPU está diseñada, pero no activada.** Hoy se coordina a mano.

## Lo siguiente

- Leer YouTube de forma automática con su API.
- Evaluar las predicciones y el pronóstico cuando los 14 videos tengan 7 días.
- Un corte semanal hasta el cierre, el 28 de febrero de 2027.
