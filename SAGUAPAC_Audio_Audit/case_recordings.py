"""Resumen por encuesta de todas sus grabaciones, conservando cada evidencia."""


def summarize_recordings(recordings):
    active = [a for a in recordings if a.get('review_state') != 'Excluido']
    completed = sum(a.get('transcript_state') == 'completada' for a in active)
    fields = {}
    for audio in active:
        for comparison in audio.get('comparison', []):
            key = comparison.get('field') or comparison.get('label')
            if not key:
                continue
            item = fields.setdefault(key, {'field': key, 'label': comparison.get('label', key), 'evidence': []})
            if audio.get('transcript_state') == 'completada' and comparison.get('evidence') and comparison.get('result') != 'sin_evidencia':
                item['evidence'].append({'audio_id': audio['id'], 'filename': audio['filename'],
                    'expected': comparison.get('expected'), 'observed': comparison.get('observed'),
                    'result': comparison.get('result'), 'fragment': comparison['evidence'].get('fragment'),
                    'start': comparison['evidence'].get('start'), 'end': comparison['evidence'].get('end')})
    for item in fields.values():
        results = {e['result'] for e in item['evidence']}
        item['conflict'] = 'discrepancia' in results and bool(results & {'coincide', 'posible_coincidencia'})
    covered = sum(bool(f['evidence']) for f in fields.values())
    all_transcribed = bool(active) and completed == len(active)
    return {'total': len(recordings), 'active': len(active), 'excluded': len(recordings)-len(active),
            'transcribed': completed, 'pending': len(active)-completed, 'all_transcribed': all_transcribed,
            'all_validated': all_transcribed and all(a.get('review_state') == 'Validado' for a in active),
            'coverage_percent': round(covered * 100 / len(fields), 1) if fields else None,
            'fields': list(fields.values()), 'conflicts': sum(f['conflict'] for f in fields.values())}
