# Fase 5 · Dashboard en Power BI

El informe está guardado **como código** en [`dashboard/`](../dashboard/): el modelo en TMDL y las páginas en PBIR, no un `.pbix` binario. Así cada cambio en una medida o en un gráfico se ve en el diff. Lo genera [`dashboard/generar.py`](../dashboard/generar.py) a partir de [`data/marts/`](../data/marts/).

![Página Resumen](img/dashboard_resumen.jpg)
![Página Contenido](img/dashboard_contenido.jpg)

## Abrirlo

1. Clona el repositorio y abre `dashboard/AgenticVideoStudio.pbip` con Power BI Desktop (probado con la versión 2.161). No hace falta cuenta.
2. Pulsa **Actualizar ahora**. La primera vez pregunta cómo acceder a GitHub: elige **Anónimo → Conectar**.
3. Si aparece «Tiene cambios pendientes en sus consultas», pulsa **Aplicar cambios**.

Los datos se leen de este repositorio en GitHub. Para usar una carpeta local, cambia el parámetro `OrigenDatos` (con barra final) o genera el proyecto con `--origen`.

## Páginas

| Página | Pregunta que responde |
|---|---|
| Resumen | ¿Cuánto alcance hay, en qué red y con qué videos? |
| Contenido | ¿Qué formatos, temas y duraciones funcionan, y con cuántos videos detrás? |
| Producción y coste | ¿Cuánto se paga, cuánto se renderiza y cuánta supervisión necesita cada tanda? |
| Detalle por video | Una fila por video, con filtros |

## Reglas del modelo

- **21 medidas DAX**, agrupadas en carpetas y con descripción.
- **Madurez:** la mediana de vistas por video y el coste por 1.000 vistas solo cuentan videos con 7 días o más en todas sus redes.
- **Retenciones separadas:** YouTube («se quedó a mirar») y TikTok («vio el video completo») tienen su medida y su gráfico.
- **Coste desconocido = vacío**, nunca cero. El coste por 1.000 vistas se queda vacío al filtrar por red, porque el coste no se reparte entre redes.
- **Pagado, equivalente API y electricidad** son tres medidas que no se suman.
- **Muestra a la vista:** cada barra de formato o tema lleva entre paréntesis cuántos videos maduros tiene detrás.
- **Programado no es cero:** los videos programados salen en el detalle con las vistas vacías hasta que se publican.
- **Títulos neutros:** 14 videos llevan groserías en el título. El dashboard muestra una versión neutra (`display_title`, en [`display_titles.csv`](../data/catalog/display_titles.csv)); el título original sigue en la columna `title`.
- **El color sigue a la red** en todos los gráficos, con una paleta validada para daltonismo.

## Comprobaciones

- `tests/test_dashboard.py` comprueba en CI que cada campo del informe existe en el modelo, que las relaciones y medidas usan columnas reales y que no hay rutas personales.
- Los JSON del informe se validaron con los esquemas públicos de Microsoft, y las cuatro páginas se abrieron con datos en Power BI Desktop.

## Regenerar

```bash
python dashboard/generar.py --forzar
```

Sobrescribe el proyecto, incluidos los cambios hechos a mano en Power BI Desktop.

## Limitaciones

- Solo 38 videos son maduros. Varios formatos y temas tienen uno o dos: son pistas, no conclusiones.
- Las cifras son de los cortes del 8, el 17 y el 19 de diciembre de 2026, y cada publicación usa su última lectura.
