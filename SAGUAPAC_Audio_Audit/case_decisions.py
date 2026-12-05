"""Audited case decisions bound to the exact survey and audio evidence reviewed."""
import hashlib
import json
from case_recordings import summarize_recordings

PREFIX='case_decision:'


def evidence(db,sid):
    survey=db.execute('SELECT data_json FROM surveys WHERE id=?',(sid,)).fetchone()
    if not survey:raise ValueError('El caso ya no existe en la base activa.')
    recordings=[dict(r) for r in db.execute("SELECT * FROM audios WHERE survey_id=? AND exclusion_reason NOT LIKE 'AUTO_DUPLICADO:%' ORDER BY id",(sid,))]
    keys=('id','file_hash','transcript','transcript_state','review_state','exclusion_reason','link_state','duration_s','audio_state')
    content={'survey':json.loads(survey['data_json']),'recordings':[{k:a.get(k) for k in keys} for a in recordings]}
    digest=hashlib.sha256(json.dumps(content,sort_keys=True,ensure_ascii=False).encode('utf-8')).hexdigest()
    return digest,recordings


def decision_view(db,sid):
    digest,recordings=evidence(db,sid)
    row=db.execute('SELECT value FROM settings WHERE key=?',(PREFIX+sid,)).fetchone()
    decision=json.loads(row['value']) if row else None
    stale=bool(decision and decision['status'] in ('Listo','No aprobado') and decision['fingerprint']!=digest)
    return {'fingerprint':digest,'decision':decision,'stale':stale}


def decide(db,sid,action,note,actor,expected,log,now):
    if action not in ('approve','reject','reopen'):raise ValueError('Decision no admitida.')
    note=str(note or '').strip();actor=str(actor or '').strip()
    if not note or not actor:raise ValueError('Indica responsable y motivo para conservar la trazabilidad.')
    if not db.in_transaction:db.execute('BEGIN IMMEDIATE')
    current=decision_view(db,sid)
    if not expected or expected!=current['fingerprint']:raise ValueError('La evidencia cambio. Actualiza el caso antes de decidir.')
    digest,recordings=evidence(db,sid)
    active=[a for a in recordings if a['review_state']!='Excluido']
    if action=='approve':
        if not active or any(a['transcript_state']!='completada' or not any(str(segment.get('text','')).strip() for segment in json.loads(a['transcript'] or '[]')) for a in active):
            raise ValueError('Para marcar Listo, completa las transcripciones de las grabaciones activas.')
        for a in active:a['comparison']=json.loads(a['comparison_json'] or '[]')
        if summarize_recordings(active)['conflicts']:raise ValueError('Resuelve las contradicciones entre grabaciones antes de aprobar.')
        for a in active:
            db.execute("UPDATE audios SET review_state='Validado',updated_at=? WHERE id=?",(now(),a['id']))
            log(db,a['id'],'audio_validado_con_caso',{'survey_id':sid,'actor':actor,'note':note,'previous_state':a['review_state']})
    elif action=='reopen':
        for a in active:
            db.execute("UPDATE audios SET review_state='Revisar',updated_at=? WHERE id=?",(now(),a['id']))
            log(db,a['id'],'audio_reabierto_con_caso',{'survey_id':sid,'actor':actor,'note':note,'previous_state':a['review_state']})
    status={'approve':'Listo','reject':'No aprobado','reopen':'Revisar'}[action]
    decision={'status':status,'actor':actor[:160],'actor_type':'responsable_declarado','note':note[:2000],'at':now(),'fingerprint':evidence(db,sid)[0]}
    previous=current['decision']
    db.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(PREFIX+sid,json.dumps(decision,ensure_ascii=False)))
    log(db,None,'decision_caso',{'survey_id':sid,'action':action,'previous':previous,'decision':decision,'recording_ids':[a['id'] for a in recordings]})
    return decision


def invalidate_changed_decisions(db,log,now):
    for row in db.execute('SELECT key,value FROM settings WHERE key LIKE ?', (PREFIX+'%',)).fetchall():
        sid=row['key'][len(PREFIX):];old=json.loads(row['value'])
        if old['status'] not in ('Listo','No aprobado'):continue
        if not db.execute('SELECT 1 FROM surveys WHERE id=?',(sid,)).fetchone():continue
        current=decision_view(db,sid)
        if current['stale']:
            new={'status':'Revisar','actor':'Sistema','note':'Cambio de evidencia posterior a la decision.','at':now(),'fingerprint':current['fingerprint']}
            db.execute('UPDATE settings SET value=? WHERE key=?',(json.dumps(new,ensure_ascii=False),row['key']))
            log(db,None,'caso_reabierto_por_cambio_evidencia',{'survey_id':sid,'previous':old,'decision':new})
