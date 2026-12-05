"""Evidence-led review of completed KoBo cases against associated transcripts.

This produces review signals, not fraud decisions. Matching remains conservative:
exact phone + interview day must identify one effective case.
"""
from __future__ import annotations

import json
import re
import uuid
from collections import defaultdict

from recording_match import match_recording

SETTING_KEY = 'human_audit:latest'
AUTO_DUPLICATE = 'AUTO_DUPLICADO:'

# Analyst-assisted review notes for the 16 requested effective cases. These are
# deliberately separate from approval decisions: the evidence is transcript
# text and still needs a human to confirm the audio and KoBo record.
CURATED_REVIEWS = {
    '432': ('Revisado · requiere aclaración', [('P37/P40','La transcripción mezcla respuestas afirmativas y negativas sobre la explicación y el resultado de la gestión. P40 en KoBo figura como “No sabe / No recuerda”; revisar el tramo con el audio antes de corregir.','amber')], 0, 0, 0),
    '433': ('Revisado · discrepancia', [('P33','KoBo registra “Muy insatisfecho”; en el tramo revisado la respuesta transcrita es “Excelente”. Confirmar que corresponden a la misma pregunta y llamada.','alta')], 0, 1, 1),
    '452': ('Revisado · requiere aclaración', [('P48','KoBo registra edad 60, pero la persona no llega a declarar una edad en el tramo transcrito y rechaza continuar con esa pregunta. El dato no queda respaldado.','amber'),('P10/P36','Agencia y tiempo de atención requieren cotejo: la respuesta de KoBo no queda claramente enlazada con la respuesta transcrita.','amber')], 0, 0, 0),
    '453': ('Revisado · evidencia incompleta', [('P29','La respuesta de tiempo de respuesta no quedó identificada con claridad en el texto revisado. No cambiar el valor sin escuchar el audio.','amber')], 0, 0, 0),
    '454': ('Revisado · discrepancia', [('P40','KoBo marca resolución completa; la transcripción indica que la cuenta seguía alta y que el problema no se había resuelto. Confirmar que se habla de la misma gestión.','alta')], 0, 1, 1),
    '455': ('Revisado · requiere aclaración', [('P40/P46','KoBo registra “No sabe / No recuerda”; la conversación sugiere que la gestión seguía en proceso, pero la respuesta no es concluyente. P46 no se localizó de forma inequívoca en el texto revisado.','amber')], 0, 0, 0),
    '458': ('Revisado · sin incidencia textual identificada', [], 0, 0, 0),
    '459': ('Revisado · respuesta no sustentada', [('P38','KoBo registra “Muy buen conocimiento”, pero la persona no presenció la atención del personal y no aporta base directa para evaluar su conocimiento. Verificar respuesta y ruta del cuestionario.','amber')], 0, 0, 0),
    '460': ('Revisado · concordancia parcial', [], 3, 0, 3),
    '464': ('Revisado · requiere aclaración', [('P2','KoBo guarda 5 (“Muy fácil”); la respuesta transcrita dice “5 puntos” y luego “la mitad en 50%”, expresión internamente ambigua. Se excluye del porcentaje hasta escuchar el audio.','amber')], 1, 0, 1),
    '465': ('Revisado · sin incidencia textual identificada', [], 0, 0, 0),
    '466': ('Revisado · concordancia parcial', [], 5, 0, 5),
    '467': ('Revisado · concordancia parcial', [], 6, 0, 6),
    '468': ('Revisado · concordancia parcial', [], 1, 0, 1),
    '470': ('Revisado · discrepancia por confirmar', [('P40','KoBo registra resolución completa, mientras que el relato sobre la solicitud y el descuento sugiere que el asunto pudo quedar sin resolver. Escuchar el fragmento completo antes de corregir.','amber')], 2, 1, 3),
    '471': ('Revisado · concordancia parcial', [], 3, 0, 3),
}


def apply_curated_reviews(report):
    """Attach the requested case review without converting it into a decision."""
    by_kobo = {str(c.get('kobo_id') or ''): c for c in report.get('cases', [])}
    for kobo_id, (status, notes, matches, mismatches, checked) in CURATED_REVIEWS.items():
        case = by_kobo.get(kobo_id)
        if not case:
            continue
        for field, detail, severity in notes:
            case['findings'].append(_finding(
                'revision_asistida_' + re.sub(r'[^a-z0-9]+', '_', field.lower()).strip('_'),
                'alta' if severity == 'alta' else 'media', 'media',
                'Incidencia de auditoría asistida · ' + field, detail,
                '', [], field))
        case['reviewed'] = True
        case['reviewed_at'] = report.get('created_at')
        case['review_actor'] = 'Auditoría asistida (IA)'
        case['review_status'] = status
        case['review_note'] = (case.get('review_note') or '') + ' Revisión asistida de transcripción registrada; requiere confirmación humana y no constituye aprobación.'
        case['concordance'] = {
            'percent': round(100 * matches / checked, 1) if checked else None,
            'concordant': matches, 'discrepant': mismatches,
            'evaluable': checked, 'not_evaluable': max(0, 0),
            'basis': 'Campos revisados manualmente con evidencia textual disponible; ver numerador/denominador en la matriz.',
        }
    findings = [f for c in report.get('cases', []) for f in c.get('findings', [])]
    report['summary'].update({
        'reviewed_cases': sum(bool(c.get('reviewed')) for c in report.get('cases', [])),
        'cases_requiring_review': sum(bool(c.get('findings')) for c in report.get('cases', [])),
        'findings': len(findings),
        'critical': sum(f.get('severity') == 'critica' for f in findings),
        'high': sum(f.get('severity') == 'alta' for f in findings),
        'medium': sum(f.get('severity') == 'media' for f in findings),
    })
    report['method'] += ' Los 16 casos solicitados incluyen una revisión asistida documentada; revisar no equivale a aprobar. El porcentaje de concordancia usa solo campos evaluables consignados.'
    return report


def _norm(value):
    import unicodedata
    value = unicodedata.normalize('NFKD', str(value or '').lower())
    value = ''.join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r'\s+', ' ', value).strip()


def _transcript(audio):
    try:
        segments = json.loads(audio.get('transcript') or '[]')
    except (TypeError, json.JSONDecodeError):
        segments = []
    return ' '.join(str(s.get('text') or '') for s in segments).strip()


def _finding(code, severity, confidence, title, detail, evidence, audio_ids, field=None):
    return {
        'code': code, 'severity': severity, 'confidence': confidence,
        'title': title, 'detail': detail, 'evidence': evidence[:700],
        'audio_ids': audio_ids, 'field': field,
        'disposition': 'Revisar con audio y KoBo; no determina fraude ni anula el caso.',
    }


def audit_case(survey, recordings):
    answers = json.loads(survey.get('data_json') or '{}')
    usable = [a for a in recordings if a.get('transcript_state') == 'completada' and a.get('transcript')]
    texts = {a['id']: _transcript(a) for a in usable}
    findings = []
    carrier_audios = []
    for audio in usable:
        text = texts[audio['id']]
        ntext = _norm(text)
        duration = audio.get('duration_s')
        carrier = any(term in ntext for term in (
            'recargue credito a su linea', 'recargue credito', 'buzon de voz',
            'no puede recibir llamadas', 'llamadas por favor recargue'))
        if carrier and (len(ntext) < 500 or (duration is not None and duration < 30)):
            carrier_audios.append((audio, text, duration))

    if carrier_audios:
        carrier_ids = [audio['id'] for audio, _, _ in carrier_audios]
        evidence = ' | '.join(text for _, text, _ in carrier_audios)
        durations = ', '.join(f'{duration or 0:.1f} s' for _, _, duration in carrier_audios)
        findings.append(_finding(
            'grabacion_sin_entrevista', 'critica', 'alta',
            'Las grabaciones asociadas no contienen una entrevista',
            f'{len(carrier_audios)} grabación(es) asociada(s) duran {durations} y sus TXT parecen avisos de operador '
            'telefónico. KoBo registra el caso como completo. Confirmar si se vinculó audio equivocado o si la encuesta '
            'carece de respaldo; esta señal no demuestra por sí sola que se inventó.',
            evidence, carrier_ids, 'disposicion_final'))

    # Check the final outcome only when the transcript explicitly states the opposite.
    p40 = _norm(answers.get('P40') or answers.get('p40_se_resolvio_su_solicitud_o_reclamo'))
    combined = _norm(' '.join(texts.values()))
    p40_anchor = re.search(r'(?:se resolvio su solicitud|se resolvio su reclamo|se soluciono su solicitud|se soluciono su reclamo)', combined)
    if p40_anchor:
        window = combined[p40_anchor.start():p40_anchor.start() + 650]
        negative = re.search(r'\bno se (?:resolvio|soluciono) todo\b|\bno completaron\b|\bno esta resuelto\b|\bsigue en proceso\b', window)
        positive = any(term in p40 for term in ('si completamente', 'si, completamente', 'completamente'))
        if negative and positive:
            findings.append(_finding(
                'posible_error_marcado_resolucion', 'alta', 'alta',
                'Posible discrepancia en la respuesta sobre resolución',
                'KoBo marca la gestión como resuelta completamente, pero la respuesta transcrita contiene una '
                'negación explícita o indica que sigue pendiente. Revisar el audio y confirmar que ambos hablan '
                'de la misma gestión antes de corregir el registro.',
                window, [a['id'] for a in usable], 'P40'))

    total_text = sum(len(t) for t in texts.values())
    if len(usable) and total_text < 500 and not any(f['code'] == 'grabacion_sin_entrevista' for f in findings):
        findings.append(_finding(
            'transcripcion_insuficiente', 'alta', 'media',
            'La transcripción es demasiado breve para respaldar una encuesta completa',
            f'KoBo indica disposición “{answers.get("disposicion_final", "") or "sin dato"}”, pero el texto disponible '
            f'suma {total_text} caracteres. Revisar archivo, continuidad y posible error de asociación.',
            ' '.join(texts.values()), [a['id'] for a in usable], 'disposicion_final'))

    if findings:
        status = 'Requiere revisión'
    elif usable:
        status = 'Sin contradicción crítica detectada en las verificaciones automáticas'
    else:
        status = 'Sin transcripción utilizable'
    return {
        'survey_id': survey['id'], 'kobo_id': answers.get('kobo_record_id', ''),
        'interview_date': survey.get('interview_date'), 'interviewer': answers.get('encuestador') or survey.get('interviewer') or '',
        'status': status, 'transcribed_recordings': len(usable), 'recordings_reviewed': len(recordings),
        'transcript_characters': total_text, 'findings': findings,
        'review_note': 'Revisión asistida de evidencia textual. La atribución de hablantes no está disponible en estos TXT; '
                       'ningún indicador equivale a una conclusión de fraude.',
    }


def build_report(db, now):
    aliases = {r['key'][len('survey_alias:'):] for r in db.execute(
        "SELECT key FROM settings WHERE key LIKE 'survey_alias:%'").fetchall()}
    surveys = []
    for row in db.execute('SELECT * FROM surveys'):
        if row['id'] in aliases:
            continue
        answers = json.loads(row['data_json'] or '{}')
        if str(answers.get('disposicion_final') or '').strip().lower() != 'completa':
            continue
        surveys.append(dict(row))
    audios = [dict(r) for r in db.execute(
        "SELECT * FROM audios WHERE exclusion_reason NOT LIKE 'AUTO_DUPLICADO:%'").fetchall()]
    by_survey = defaultdict(list)
    audio_owner = {}
    for audio in audios:
        phone = audio.get('phone_key') or audio.get('phone') or ''
        candidates = [s for s in surveys if s.get('phone_key') == phone]
        decision = match_recording(__import__('app').filename_metadata(audio['filename']), candidates)
        if decision.get('survey_id'):
            audio_owner[audio['id']] = decision['survey_id']
            by_survey[decision['survey_id']].append(audio)
    cases = []
    for survey in surveys:
        recordings_by_hash = {}
        for audio in by_survey.get(survey['id'], []):
            # Do not count byte-identical duplicate imports twice; retain one traceable representative.
            recordings_by_hash.setdefault(audio.get('file_hash') or audio['id'], audio)
        case = audit_case(survey, list(recordings_by_hash.values()))
        if case['transcribed_recordings']:
            cases.append(case)
    run_id = str(uuid.uuid4())
    findings = [f for c in cases for f in c['findings']]
    return {
        'run_id': run_id, 'created_at': now(), 'actor': 'Auditoría asistida (IA)',
        'method': 'Contraste conservador de TXT y respuestas KoBo con asociación única por teléfono + fecha; '
                  'solo se señalan contradicciones textuales explícitas.',
        'summary': {
            'effective_cases': len(surveys), 'cases_with_transcripts': len(cases),
            'recordings_with_transcripts': sum(c['transcribed_recordings'] for c in cases),
            'cases_requiring_review': sum(bool(c['findings']) for c in cases),
            'findings': len(findings), 'critical': sum(f['severity'] == 'critica' for f in findings),
            'high': sum(f['severity'] == 'alta' for f in findings), 'medium': sum(f['severity'] == 'media' for f in findings),
        }, 'cases': cases,
    }


def run_and_store(db, log_event, now):
    report = apply_curated_reviews(build_report(db, now))
    db.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
               (SETTING_KEY, json.dumps(report, ensure_ascii=False)))
    for case in report['cases']:
        if case['findings'] or case.get('reviewed'):
            log_event(db, None, 'auditoria_asistida_transcripcion', {
                'run_id': report['run_id'], 'survey_id': case['survey_id'], 'kobo_id': case['kobo_id'],
                'reviewed': bool(case.get('reviewed')), 'review_status': case.get('review_status'),
                'concordance': case.get('concordance'), 'findings': case['findings'],
                'actor': report['actor'],
            })
    return report
