"""Procesa la base activa, cruza grabaciones y exporta resultados sin iniciar Whisper."""
import json
import sqlite3
from datetime import datetime
import app
from survey_processing import audit_surveys


def main():
    outputs = app.ROOT / 'outputs'
    outputs.mkdir(exist_ok=True)
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup = outputs / ('respaldo_antes_procesamiento_' + stamp + '.sqlite3')
    with app.db_connect() as source, sqlite3.connect(backup) as target:
        source.backup(target)
    print('Respaldo creado. Registrando grabaciones existentes...', flush=True)
    with app.db_connect() as db:
        scan = app.scan_audio_folder(db, app.TRANSCRIPTION_INPUT_DIR)
    print(f"Audios nuevos: {len(scan.get('imported', []))}; ya registrados: {len(scan.get('already_registered', []))}; errores: {len(scan.get('errors', []))}", flush=True)
    transcripts = app.import_external_transcriptions()
    print(f"TXT importados: {len(transcripts['imported'])}; sin resultado disponible: {len(transcripts['missing'])}", flush=True)
    with app.db_connect() as db:
        for row in db.execute('SELECT id FROM audios').fetchall():
            app.evaluate_audio(db, row['id'])
        report = audit_surveys(db)
        app.log_event(db, None, 'encuestas_procesadas', {'count': report['count'], 'flagged': report['flagged'], 'without_audio': report['without_audio']})
    report['audio_scan'] = scan
    report['transcriptions'] = transcripts
    (outputs / 'procesamiento_encuestas.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    data = app.get_data({})
    (outputs / 'SAGUAPAC_matriz_auditoria.xlsx').write_bytes(app.matrix_xlsx(data))
    print(f"Encuestas: {report['count']}; para revisar: {report['flagged']}; sin audio: {report['without_audio']}", flush=True)
    print('Reporte JSON y matriz Excel actualizados en outputs.', flush=True)


if __name__ == '__main__':
    main()
