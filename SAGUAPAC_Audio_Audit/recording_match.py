"""Conservative matching using phone and the interview day, never the nearest date."""
import json
import re
import unicodedata
from difflib import SequenceMatcher
from functools import lru_cache
from datetime import datetime, timedelta, timezone


def calendar_day(value):
    text=str(value or '').strip()
    if not text:return None
    try:
        if re.fullmatch(r'\d{8}(?:T\d{6})?',text):
            return datetime.strptime(text[:8],'%Y%m%d').date().isoformat()
        if re.fullmatch(r'\d{5}(?:\.\d+)?',text):
            return (datetime(1899,12,30)+timedelta(days=float(text))).date().isoformat()
        dt=datetime.fromisoformat(text.replace('Z','+00:00'))
        if dt.tzinfo:dt=dt.astimezone(timezone(timedelta(hours=-4)))
        return dt.date().isoformat()
    except (ValueError,OverflowError):
        return None


def interview_day(survey):
    answers=json.loads(survey.get('data_json') or '{}')
    # Start is the interview time; submission may occur on a later day.
    for key in ('start','fecha','today'):
        day=calendar_day(answers.get(key))
        if day:return day
    return calendar_day(survey.get('submitted_at'))


@lru_cache(maxsize=10000)
def _interviewee_name_from_json(raw):
    try:
        answers=json.loads(raw or '{}')
    except (TypeError,ValueError):
        answers={}
    preferred=(
        'nombre_entrevistado_nombre_de_quien_responde',
        'nombre_entrevistado',
        'nombre_del_entrevistado',
        'nombre_de_quien_responde',
        'nombre_quien_responde',
        'nombre_respondente',
    )
    normalized={re.sub(r'[^a-z0-9]+','_',unicodedata.normalize('NFKD',str(k).lower()).encode('ascii','ignore').decode()).strip('_'):v for k,v in answers.items()}
    for key in preferred:
        value=str(normalized.get(key) or '').strip()
        if value and len(name_tokens(value))>=2:
            return value
    # Handles localized KoBo column labels while excluding interviewer/contact
    # and frame names, which are not guaranteed to be the person interviewed.
    for key,value in normalized.items():
        if 'nombre' not in key or not any(part in key for part in ('entrevistado','responde','respondente')):
            continue
        value=str(value or '').strip()
        if len(name_tokens(value))>=2:
            return value
    return ''


def interviewee_name(survey):
    """Return the respondent name from KoBo, never the interviewer name."""
    if not survey:
        return ''
    return _interviewee_name_from_json(str(survey.get('data_json') or ''))


_NAME_STOP={'de','del','la','las','los','y'}


def name_tokens(value):
    text=unicodedata.normalize('NFKD',str(value or '').lower())
    text=''.join(ch for ch in text if not unicodedata.combining(ch))
    tokens=re.findall(r'[a-z]{2,}',text)
    return [token for token in tokens if token not in _NAME_STOP]


def interviewee_name_score(name, transcript):
    """Token coverage for a KoBo respondent name found in an audio transcript."""
    expected=name_tokens(name)
    actual=name_tokens(str(transcript or '')[:12000])
    return _name_token_score(name,expected,actual)


def _name_token_score(name,expected,actual):
    if len(expected)<2 or not actual:
        return {'percent':0,'matched':0,'total':len(expected),'name':str(name or '')}
    remaining=list(actual)
    matched=0
    for token in expected:
        best=None
        for index,word in enumerate(remaining):
            ratio=SequenceMatcher(None,token,word).ratio()
            if ratio>=0.84 and (best is None or ratio>best[0]):
                best=(ratio,index)
        if best is not None:
            matched+=1
            remaining.pop(best[1])
    return {'percent':round(100*matched/len(expected)),'matched':matched,'total':len(expected),'name':str(name or '')}


def match_interviewee(transcript, candidates, *, minimum=75, margin=15):
    actual=name_tokens(str(transcript or '')[:12000])
    if not actual:
        return {'status':'sin_coincidencia','survey_id':None,'percent':0,'matched':0,'total':0,'name':'','candidates':[]}
    ranked=[]
    for survey in candidates:
        name=interviewee_name(survey)
        score=_name_token_score(name,name_tokens(name),actual)
        if score['total']>=2:
            ranked.append({**score,'survey_id':survey.get('id')})
    ranked.sort(key=lambda item:(item['percent'],item['matched']),reverse=True)
    result={'status':'sin_coincidencia','survey_id':None,'percent':0,'matched':0,'total':0,'name':'','candidates':ranked[:5]}
    if not ranked:
        return result
    result.update({k:ranked[0].get(k) for k in ('percent','matched','total','name')})
    if ranked[0]['percent']<minimum:
        return result
    if len(ranked)>1 and ranked[0]['percent']-ranked[1]['percent']<margin:
        result['status']='ambiguo'
        return result
    result.update(status='coincidencia_nombre',survey_id=ranked[0]['survey_id'])
    return result


def recording_ratio(metadata, survey):
    def phone(value):
        digits=re.sub(r'\D','',str(value or ''))
        return digits[-8:] if len(digits) in (8,11,13) else ''
    audio_phone=phone(metadata.get('phone'))
    survey_phone=phone(survey.get('phone_key') or survey.get('phone'))
    audio_day=calendar_day(metadata.get('recorded_at'))
    survey_day=interview_day(survey)
    checks=[{'field':'telefono','match':bool(audio_phone and survey_phone and audio_phone==survey_phone),'available':bool(audio_phone and survey_phone)},
            {'field':'fecha','match':bool(audio_day and survey_day and audio_day==survey_day),'available':bool(audio_day and survey_day)}]
    matched=sum(c['match'] for c in checks)
    return {'percent':matched*50,'matched':matched,'total':2,'checks':checks,'recording_day':audio_day,'interview_day':survey_day}


def match_recording(metadata, candidates):
    day=calendar_day(metadata.get('recorded_at'))
    result={'status':'sin_coincidencia','survey_id':None,'recording_day':day,'phone':metadata.get('phone','')}
    if not metadata.get('phone') or not day:
        return dict(result,reason='Falta telefono o fecha valida en el nombre de la grabacion.')
    matches=[s for s in candidates if recording_ratio(metadata,s)['percent']==100]
    if len(matches)==1:
        return dict(result,status='telefono_fecha',survey_id=matches[0]['id'],reason='Telefono del archivo y fecha de entrevista coinciden con un unico caso.')
    if len(matches)>1:
        return dict(result,status='ambiguo',candidate_ids=[s['id'] for s in matches],reason='Varias encuestas comparten telefono y dia; requiere identificacion adicional.')
    return dict(result,reason='No existe una encuesta con el mismo telefono y fecha de entrevista.')
