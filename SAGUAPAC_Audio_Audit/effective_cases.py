"""El alcance efectivo se basa en la disposición final explícita de KoBo."""
import json
import unicodedata


def is_effective(answers):
    value=str(answers.get('disposicion_final','')).strip().casefold()
    value=''.join(c for c in unicodedata.normalize('NFKD',value) if not unicodedata.combining(c))
    return value == 'completa'


def effective_survey_ids(db):
    return {r['id'] for r in db.execute("SELECT id,data_json FROM surveys WHERE NOT EXISTS (SELECT 1 FROM settings WHERE key='survey_alias:'||surveys.id)")
            if is_effective(json.loads(r['data_json'] or '{}'))}


def restrict_to_effective(data):
    all_cases=data['matrix_cases']
    all_audio=data['matrix_audios']
    cases=[c for c in all_cases if is_effective(c.get('answers',{}))]
    ids={c['survey_id'] for c in cases}
    audio=[a for a in all_audio if a.get('survey_id') in ids]
    for case in cases:
        case['effective']=True
    data['matrix_cases']=cases
    data['matrix_audios']=audio
    data['audios']=[a for a in data['audios'] if a.get('survey_id') in ids]
    data['orphan_audios']=[]
    data['scope']={'effective_only':True,'rule':'KoBo disposicion_final = completa',
        'effective_cases':len(cases),'archived_cases':len(all_cases)-len(cases),
        'included_recordings':len(audio),'recordings_outside_scope':len(all_audio)-len(audio)}
    m=data['metrics']
    m.update(surveys=len(cases),audios=len(audio),transcribed=sum(a['transcript_state']=='completada' for a in audio),
        flagged=sum(a.get('risk_score',0)>=25 for a in audio),short=sum(a.get('duration_s') is not None and a['duration_s']<390 for a in audio),no_link=0)
    scores=[a['veracity_index'] for a in audio if a.get('veracity_index') is not None]
    m['avg_veracity']=round(sum(scores)/len(scores),1) if scores else None
    report=data['survey_audit']
    report['cases']=[c for c in report['cases'] if c['survey_id'] in ids]
    report['count']=len(cases)
    report['flagged']=sum(c['flagged'] for c in report['cases'])
    report['without_audio']=sum(not c['audio_count'] for c in report['cases'])
    # Full-base frequency and operator summaries are not an effective-only result.
    data['survey_summary']={'count':len(cases),'questions':[], 'question_count':0,'phone_valid_count':0,
        'note':'Para revisar respuestas efectivas, abre la encuesta en Supervisión manual.'}
    data['interviewers']=[]
    return data
