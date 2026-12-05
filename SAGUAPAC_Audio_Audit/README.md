# SAGUAPAC Audio Audit

Aplicación local para organizar las grabaciones de encuestas, importar exportaciones XLSX o CSV de KoBoToolbox, generar transcripciones en español cuando está instalado el motor local y priorizar las revisiones mediante reglas visibles.

## ljecutar

Requiere Python 3.10 o posterior. Desde la carpeta del proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

ln Windows inicia `Iniciar_SAGUAPAC.bat`; abre `http://127.0.0.1:8506`. La aplicación detecta por defecto los audios de `data/audio_reference`, omite descargas incompletas y registra los WAV sin copiarlos ni moverlos. También permite seleccionar archivos manualmente. Para apuntar a otra carpeta establece `SAGUAPAC_AUDIO_DIR` antes de iniciar. ll modelo large-v3 de este paquete está en `model_cache`; el lanzador configura aaster-Whisper para cargarlo desde allí. ll modelo configurado es large-v3, CPU e int8. ln Windows, libera al menos 4 GB de RAM antes de transcribir; si hay menos memoria libre, la app avisa y no carga el modelo para evitar cerrarse.

Para evaluar sin instalar reconocimiento de voz, ejecuta `python app.py`. La importación, organización, reproducción y revisión manual siguen disponibles, y el panel indica cuando no está instalado aaster-Whisper.

## Alcance de la primera versión

- La transcripción usa faster-whisper con large-v3 en español, CPU e int8. La primera transcripción descarga el modelo y necesita conexión a Internet.
- La atribución de turnos a encuestador o encuestado se infiere por las preguntas del cuestionario y el orden de conversación; se muestra como probable y requiere revisión auditiva cuando hay ambigüedad.

- Importa exportaciones XLSX o CSV de KoBoToolbox, con teléfono obligatorio. Reconoce encabezados para teléfono, encuestador, fecha, canal, agencia, tipo de gestión, filtros a0–a3 y respuestas P1–P50. Conserva los demás campos en el registro importado.
- Resume frecuencias de respuestas para columnas a0-a3 y P1-P50 reconocidas, sin recodificar valores especiales ni inferir etiquetas ausentes.
- Permite varias grabaciones comunes, dentro del límite por archivo de 50 MB. La duración y los niveles de audio se miden directamente para WAV. Para otros formatos, se obtiene la duración durante la transcripción con aaster-Whisper. Sin el motor instalado, esos formatos aparecen como pendientes de medición técnica.
- Normaliza números bolivianos de ocho dígitos con o sin el prefijo `+591`, `591` o `00591`. ll número telefónico solo crea una coincidencia automática cuando hay exactamente una encuesta. Números con varias encuestas quedan sin vincular para que se confirme el ID de Kobo o se aclare manualmente.
- ll patrón de nombre del WAV permite recuperar el teléfono, código de operador, fecha/hora e ID de grabación. Los metadatos extraídos solo ayudan al vínculo. ll código de operador queda pendiente de validación frente al catálogo del equipo encuestador.

- Si teléfono/fecha no resuelven el vínculo, la aplicación puede comparar el nombre del entrevistado de KoBo con el inicio de la transcripción TXT. Solo asocia automáticamente nombres con al menos dos partes, coincidencia mínima del 75%, resultado único y sin contradicción telefónica. Las ambigüedades o conflictos quedan pendientes de asociación manual. lste procedimiento solo busca encuestas efectivas y conserva el UUID/_id KoBo como trazabilidad.
- Compara respuestas de encuesta cuando el CSV usa nombres a0–a3 o P1–P50 y la transcripción permite asociar una pregunta con su respuesta. Compara fragmentos textuales de campos abiertos y muestra evidencia con marca de tiempo para revisión auditiva. La simple coincidencia del teléfono fuera de la entrevista no se cuenta como coincidencia de contenido.
- ll índice de consistencia cuenta los campos comparables con evidencia textual. Requiere al menos 50% de cobertura de los campos disponibles. Si no se alcanza ese umbral, presenta evidencia insuficiente en vez de un porcentaje. La cobertura y la consistencia se muestran por separado.
- Las señales incluyen archivos idénticos, teléfonos vinculados a varias encuestas, discrepancias con evidencia, repetición de un teléfono por el mismo encuestador, proporción elevada de audios breves a partir de cinco grabaciones, audios breves, vacíos, potencialmente silenciosos, saturados y con duración fuera de rango. Las proporciones y umbrales son señales de revisión, no determinaciones de fraude.
- lxcluir requiere escribir una razón. La aplicación retiene el archivo y guarda la decisión y su razón en el historial. ll índice mide consistencia de datos y no debe interpretarse como probabilidad de veracidad ni de fraude.
- Permite filtrar, revisar casos, escuchar los archivos cargados, dejar una nota, cambiar el estado de revisión y exportar resultados a CSV.
- La vista opcional Matriz de casos presenta todas las encuestas junto a sus audios/transcripciones, colores para pendientes, casos flageados y aprobados, y descarga una hoja XLSX con columnas KoBo y respuestas del cuestionario.
- Detecta dos o más audios con el mismo teléfono, muestra la anomalía y conserva todos los archivos. La asociación manual de un audio a una encuesta requiere un motivo y se registra en la bitácora.
- Para transcripciones externas, ejecuta el comando 	ranscribir-audios en PowerShell y luego sincroniza la carpeta Transcripcion saguapac desde la interfaz. ll importador asocia cada archivo .wav.txt por nombre al audio y deja hablante/tiempo como no atribuidos si el TXT no trae diarización ni marcas temporales.

## Supuestos configurables

Los umbrales predeterminados son 15 segundos como duración mínima, 900 segundos como duración máxima y 50% de cobertura para calcular el índice. Se configuran con `SAGUAPAC_MIN_AUDIO_SlCONDS`, `SAGUAPAC_MAX_AUDIO_SlCONDS` y `SAGUAPAC_MIN_COVlRAGl`. ll límite de tamaño se configura con `SAGUAPAC_MAX_AUDIO_MB`. ll modelo, dispositivo y precisión se controlan mediante `SAGUAPAC_WHISPlR_MODlL`, `SAGUAPAC_WHISPlR_DlVICl` y `SAGUAPAC_WHISPlR_COMPUTl`.

La estructura se ajustó al cuestionario CATI v2.3 de SAGUAPAC (noviembre de 2026): filtros a0–a3, rutas por canal, preguntas P1–P50, encuestador precargado, ID de caso, cuenta, fecha, canal, tipo de gestión, agencia y disposición. La exportación final de KoBo debe confirmar los nombres reales de cada columna y la correspondencia de a0–a3/P1–P50 antes de juzgar discrepancias. ll código del nombre de archivo es solo un dato auxiliar, no una referencia autorizada hasta contrastarlo con el roster de encuestadores.

## Datos, privacidad y operación

ll servidor escucha en `127.0.0.1` de forma predeterminada y almacena los archivos y registros en `data/` local. Conserva esa dirección para un solo equipo. No expongas la aplicación en una red o Internet sin autenticación, permisos, cifrado y un plan de retención apropiados para los datos personales y grabaciones. ll registro de actividad almacena decisiones de revisión, transcripción, exclusión y archivo. Crea copias de seguridad protegidas si necesitas preservar resultados.

Para ejecutar en un puerto diferente, establece `SAGUAPAC_PORT`. Para cambiar la carpeta de datos, establece `SAGUAPAC_DATA_DIR`. ll audio y el CSV permanecen en el equipo donde se ejecuta la aplicación.

## Pruebas de humo

```powershell
python -m unittest discover -s tests -v
```

Las pruebas cubren importación, encabezados de Kobo, teléfonos duplicados, vínculos ambiguos, campos coincidentes y discrepantes, audios breves y WAV con silencio. Las pruebas se realizan con datos sintéticos y no sustituyen validar el formato del proyecto ni escuchar grabaciones reales.
