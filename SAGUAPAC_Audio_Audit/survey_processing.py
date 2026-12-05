"""Controles reproducibles de encuestas, sin alterar las respuestas originales."""
import json
from collections import defaultdict
from datetime import datetime


def audit_surveys(db):
    records = [dict(r) for r in db.execute("SELECT * FROM surveys WHERE NOT EXISTS (SELECT 1 FROM settings WHERE key='survey_alias:'||surveys.id)")]
    audio_rows = [dict(r) for r in db.execute("SELECT * FROM audios WHERE exclusion_reason NOT LIKE 'AUTO_DUPLICADO:%'")]
    indexes = {k: defaultdict(list) for k in ('phone', 'kobo_id', 'uuid', 'answers')}
    cases = []
    by_audio = defaultdict(list)
    for audio in audio_rows:
        if audio.get('survey_id'):
            by_audio[audio['survey_id']].append(audio)
    for record in records:
        values = json.loads(record.get('data_json') or '{}')
        answers = {k: v for k, v in values.items() if k[:1] in ('F', 'P') and k[1:].isdigit() and str(v).strip()}
        case = {'survey_id': record['id'], 'kobo_record_id': values.get('kobo_record_id', ''),
                'id_de_caso': values.get('id_de_caso') or values.get('id_caso', ''), 'issues': [],
                'answered_controls': len(answers), 'audio_count': len(by_audio[record['id']])}
        cases.append(case)
        def issue(code, level, detail):
            case['issues'].append({'code': code, 'level': level, 'detail': detail})
        if not record.get('phone_key'):
            issue('telefono_invalido', 'alerta', 'Teléfono vacío o no normalizable; requiere asociación manual.')
        if not case['kobo_record_id']:
            issue('sin_id_kobo', 'alerta', 'No consta _id técnico de KoBo en la exportación.')
        if not case['id_de_caso']:
            issue('id_caso_vacio', 'informativo', 'ID de caso vacío; conservar trazabilidad con _id/UUID de KoBo.')
        if not case['audio_count']:
            issue('sin_audio', 'pendiente', 'No hay grabación asociada; contenido sin contrastar.')
        if case['audio_count'] > 1:
            issue('varias_grabaciones', 'alerta', f"{case['audio_count']} grabaciones asociadas; revisar continuidad o intentos de contacto.")
        for audio in by_audio[record['id']]:
            if audio.get('transcript_state') != 'completada':
                issue('sin_transcripcion', 'pendiente', f"Transcripción pendiente/error: {audio['filename']}")
            for reason in json.loads(audio.get('risk_reasons') or '[]'):
                issue('senal_audio', 'alerta', reason)
        start, end = values.get('start'), values.get('end')
        if start and end:
            try:
                elapsed = (datetime.fromisoformat(end.replace('Z', '+00:00')) - datetime.fromisoformat(start.replace('Z', '+00:00'))).total_seconds()
                case['survey_duration_s'] = elapsed
                if elapsed < 0:
                    issue('fechas_invertidas', 'alerta', 'La finalización es anterior al inicio de la encuesta.')
            except (ValueError, TypeError):
                issue('fecha_no_interpretable', 'informativo', 'No se pudo interpretar el inicio/finalización de KoBo.')
        for key, value in (('phone', record.get('phone_key')), ('kobo_id', case['kobo_record_id']), ('uuid', values.get('kobo_uuid'))):
            if value:
                indexes[key][value].append(case)
        if len(answers) >= 5:
            indexes['answers'][json.dumps(answers, sort_keys=True, ensure_ascii=False)].append(case)
    definitions = [('phone', 'telefono_compartido', 'Teléfono compartido por varias encuestas; no demuestra duplicación de entrevista.'),
                   ('kobo_id', 'id_kobo_duplicado', '_id de KoBo repetido en la base activa.'),
                   ('uuid', 'uuid_duplicado', 'UUID de KoBo repetido en la base activa.'),
                   ('answers', 'respuestas_identicas', 'Patrón de al menos cinco respuestas idénticas; revisar contexto y audio.')]
    groups = []
    for index, code, description in definitions:
        for members in indexes[index].values():
            if len(members) > 1:
                ids = [c['kobo_record_id'] or c['survey_id'] for c in members]
                groups.append({'code': code, 'records': ids})
                for case in members:
                    case['issues'].append({'code': code, 'level': 'alerta', 'detail': description + ' Registros: ' + ', '.join(ids)})
    for case in cases:
        case['flagged'] = any(x['level'] == 'alerta' for x in case['issues'])
        case['status'] = 'Revisar' if case['flagged'] else 'Pendiente de contraste' if any(x['level'] == 'pendiente' for x in case['issues']) else 'Controles estructurales completados'
    return {'count': len(cases), 'flagged': sum(c['flagged'] for c in cases),
            'without_audio': sum(not c['audio_count'] for c in cases), 'groups': groups, 'cases': cases,
            'scope': 'Controles estructurales y señales. Los saltos/obligatoriedad requieren reglas del formulario y no se deducen de celdas vacías.'}
