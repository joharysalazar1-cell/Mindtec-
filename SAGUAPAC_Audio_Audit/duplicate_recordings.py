"""Dismiss redundant DB rows while retaining evidence and audit history."""
from collections import defaultdict

PREFIX='AUTO_DUPLICADO:'


def dismiss_duplicates(db, effective_ids, log, now):
    groups=defaultdict(list)
    for row in db.execute('SELECT * FROM audios'):
        audio=dict(row)
        if audio.get('file_hash') and audio.get('review_state')!='Excluido':
            groups[audio['file_hash']].append(audio)
    dismissed=[]
    for digest,group in groups.items():
        if len(group)<2:continue
        canonical=min(group,key=lambda a:(a.get('survey_id') not in effective_ids,
            a.get('review_state')!='Validado',a.get('transcript_state')!='completada',
            a.get('link_state')!='asociacion_manual',a.get('created_at') or '',a['id']))
        for audio in group:
            if audio['id']==canonical['id']:continue
            reason=PREFIX+canonical['id']
            db.execute("UPDATE audios SET review_state='Excluido',exclusion_reason=?,updated_at=? WHERE id=?",(reason,now(),audio['id']))
            detail={'canonical_id':canonical['id'],'duplicate_id':audio['id'],'sha256':digest,'previous_review':audio.get('review_state'),'survey_id':audio.get('survey_id'),'files_deleted':False}
            log(db,audio['id'],'copia_identica_descartada_automaticamente',detail)
            dismissed.append(detail)
    return dismissed
