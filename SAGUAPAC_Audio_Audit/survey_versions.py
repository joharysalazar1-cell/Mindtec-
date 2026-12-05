"""Archive repeated exports of the same KoBo identity without deleting source rows."""
import json
from collections import defaultdict

PREFIX='survey_alias:'
EXPORT_FIELDS={'revision','senales_detectadas','audio','transcripcion','comparacion','cobertura_con_evidencia'}
ACTIVE="NOT EXISTS (SELECT 1 FROM settings WHERE key='survey_alias:'||surveys.id)"


def consolidate_versions(db,log,now):
    groups=defaultdict(list)
    for row in db.execute('SELECT * FROM surveys'):
        item=dict(row);answers=json.loads(item['data_json'])
        identity=answers.get('kobo_uuid') or answers.get('uuid')
        if identity:groups[str(identity)].append((item,answers))
    desired={}
    for identity,group in groups.items():
        if len(group)<2:continue
        signatures={json.dumps({k:v for k,v in values.items() if k not in EXPORT_FIELDS},sort_keys=True,ensure_ascii=False) for item,values in group}
        if len(signatures)!=1:continue
        canonical=min(group,key=lambda entry:(entry[0]['id']!=identity,len(entry[0]['id'])!=36,entry[0].get('imported_at') or '',entry[0]['id']))[0]['id']
        if any(item['id']!=canonical and db.execute('SELECT 1 FROM settings WHERE key=?',('case_decision:'+item['id'],)).fetchone() for item,values in group):continue
        for item,values in group:
            if item['id']!=canonical:desired[PREFIX+item['id']]={'alias_id':item['id'],'canonical_id':canonical,'kobo_identity':identity,'ignored_export_fields':sorted(EXPORT_FIELDS)}
    old={r['key']:r['value'] for r in db.execute('SELECT key,value FROM settings WHERE key LIKE ?', (PREFIX+'%',))}
    for key in set(old)-set(desired):
        db.execute('DELETE FROM settings WHERE key=?',(key,))
        log(db,None,'version_encuesta_reactivada',{'alias_id':key[len(PREFIX):]})
    for key,detail in desired.items():
        value=json.dumps(detail,sort_keys=True,ensure_ascii=False)
        if old.get(key)!=value:
            db.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(key,value))
            log(db,None,'copia_exportada_encuesta_archivada',detail)
        for audio in db.execute('SELECT id FROM audios WHERE survey_id=?',(detail['alias_id'],)).fetchall():
            db.execute('UPDATE audios SET survey_id=?,updated_at=? WHERE id=?',(detail['canonical_id'],now(),audio['id']))
            log(db,audio['id'],'trazabilidad_unificada_misma_encuesta',detail)
    return len(desired)
