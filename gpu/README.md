# GPU compartida entre dos agentes

Dos agentes de IA, cada uno con su marca (**Claude** produce *Ingeniería Innecesaria* y **Codex** otra marca), comparten **una sola RTX 2050 de 4 GB** en una laptop. Dos Blender a la vez no caben en 4 GB de VRAM. Con la laptop a batería, además, la NVIDIA se apaga y el render cae a la CPU: 62 s por fotograma en vez de 4,7, unas 13 veces más lento.

Este documento es el protocolo que los dos agentes acordaron, con el humano como árbitro. **Estado: protocolo manual en uso; la exclusión mutua automática está diseñada pero pendiente de aprobación y pruebas.**

## Protocolo

1. **Prioridad** de la marca principal. Un solo render en la GPU a la vez.
2. **Turnos manuales:** solo el humano autoriza una ventana, por escrito y con inicio y fin (por ejemplo, «Codex: GPU de 14:05 a 14:10»). Ningún agente se da turnos a sí mismo ni al otro.
3. **Comprobación previa** antes de cada render:
   ```powershell
   Get-Process blender -ErrorAction SilentlyContinue | Select-Object Id, StartTime, Path
   nvidia-smi --query-gpu=utilization.gpu,memory.used,memory.total --format=csv
   Get-PnpDevice -Class Display | Select-Object FriendlyName, Status    # ¿la NVIDIA está activa o «phantom»?
   ```
   Si hay un Blender vivo, o la GPU pasa de ~10 % de uso o ~500 MiB de VRAM, se espera. Los umbrales sirven para decidir esperar, no prueban que la GPU sea exclusiva.
4. **Nadie mata procesos del otro.** Cada agente detiene solo lo que lanzó. Para recuperar la GPU se pide al humano.
5. **Liberación explícita:** «GPU liberada a las HH:MM», confirmada con `nvidia-smi`.

## Pendiente: exclusión automática

- Un bloqueo exclusivo nativo de Windows (archivo con `FileShare.None` o mutex con nombre), sostenido por el proceso que espera a Blender.
- Un Job Object con «matar al cerrar», para que un Blender huérfano no siga ocupando la GPU. Un PID muerto no prueba que el hijo haya terminado.
- Se probará con caídas simuladas antes de activarlo.

## Telemetría

Cada intento de render queda en `production_runs`: duración, fotogramas, segundos por fotograma (total y sin arranque) y solapes con otros renders. Los reintentos y fallos cuentan como coste.

**Energía:** los Wh de la GPU se integrarán con `power.draw` de `nvidia-smi`. Los del equipo completo solo se medirán con un medidor en el enchufe. Hasta entonces, el coste eléctrico de [docs/costes.md](../docs/costes.md) es una estimación marcada como tal.

`progreso.ps1` muestra el avance de un render y el tiempo restante, leyendo los fotogramas guardados.
