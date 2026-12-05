# Procesamiento de encuestas SAGUAPAC

## Desde la plataforma

1. Importa la exportación XLSX o CSV de KoBo. Reemplazar la base requiere confirmar en la interfaz.
2. Pulsa **Procesar encuestas y cruces**. Registra audios recursivamente desde la carpeta configurada, sin ejecutar el motor interno de Whisper.
3. El sistema busca recursivamente los archivos `.wav.txt` generados por `transcribir-audios`. Si encuentra varios textos diferentes para el mismo nombre de audio, deja el caso pendiente para evitar elegir uno arbitrariamente.
4. Abre **Vista matriz**. Cada encuesta muestra sus respuestas, todas las grabaciones asociadas, transcripción disponible e incidencias.
5. Las asociaciones manuales requieren motivo. Una coincidencia telefónica única permite asociar varias grabaciones a la misma encuesta; teléfonos compartidos por varias encuestas requieren revisión.
6. Registra tu decisión y descarga la matriz XLSX. El color rojo significa señal para investigar; verde requiere validación manual; amarillo indica pendiente.

## Procesamiento por archivo

`Procesar_Encuestas.bat` ejecuta el mismo flujo sobre la base activa y conserva un respaldo SQLite previo. Genera `outputs/procesamiento_encuestas.json` y `outputs/SAGUAPAC_matriz_auditoria.xlsx`. Revisa el mensaje de finalización o los errores antes de usar los resultados como lote terminado.

## Controles implementados

### Resultados de transcripción existentes

Al iniciar el servidor se activa la sincronización de los TXT existentes. Revisa la carpeta de salida y sus subcarpetas cada 15 segundos. La pantalla consulta el estado cada 20 segundos; el botón de sincronización permite solicitar una comprobación manual.

Cada grabación muestra si el texto ya estaba procesado, fue incorporado o actualizado, está en escritura o tiene varios resultados incompatibles. Un texto sin cambios conserva la aprobación previa y no genera eventos de importación duplicados. Si cambia una transcripción ya guardada, el audio vuelve a revisión; las exclusiones explícitas se conservan. Los TXT recién modificados se dejan para la siguiente comprobación. La sincronización solo incluye grabaciones asociadas a casos efectivos y nunca ejecuta el motor de transcripción.

- Teléfono vacío o inválido.
- Teléfono compartido por varias encuestas.
- Identificadores KoBo o UUID repetidos.
- ID de caso vacío, mostrado como incidencia informativa conservando la llave KoBo.
- Patrones de al menos cinco respuestas iguales entre registros, como señal para investigar.
- Finalización anterior al inicio y fechas no interpretables.
- Ausencia de audio o transcripción.
- Varias grabaciones por caso y señales técnicas calculadas sobre sus audios.

Las celdas vacías de preguntas no se consideran errores automáticamente: pueden corresponder a saltos válidos. Para comprobar obligatoriedad, rutas y rangos de respuesta hace falta integrar las reglas exactas del formulario KoBo. La atribución de hablantes y los tiempos no se inventan cuando el TXT externo no los contiene.

El porcentaje documental equivale a la cobertura de controles con evidencia textual y vínculo inequívoco. No mide probabilidad de fraude ni constituye una medida calibrada de confiabilidad del encuestado. El índice de consistencia se muestra separado cuando alcanza la cobertura mínima configurada.

## Estado de ejecución

La sintaxis Python y JavaScript fue comprobada después de conectar este flujo. El intento de procesar el lote local quedó bloqueado por la revisión automática del entorno al detectar una conexión externa de telemetría cuyo emisor y contenido no se identificaron. No se confirmó el cierre del lote ni se relanzó el servidor. Las variables de telemetría del lanzador no demuestran por sí solas que esa conexión esté resuelta.
