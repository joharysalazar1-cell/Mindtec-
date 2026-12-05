"""Sincroniza TXT existentes sin retranscribir ni duplicar revisiones."""
import hashlib
import json
import threading
import time
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path

_lock=threading.Lock()
_started=False
META_PREFIX='external_transcript:'


@contextmanager
def _connection(connect):
    db=connect()
    try:
        with db:
            yield db
    finally:
        db.close()


def synchronize(output_dir, db_connect, effective_ids_fn, evaluate, log, now, audio_ids=None):
    if not _lock.acquire(blocking=False):
        return {'busy':True,'imported':[],'updated':[],'already_processed':[],'missing':[], 'conflicts':[], 'writing':[], 'errors':[], 'output_dir':str(output_dir)}
    result={k:[] for k in ('imported','updated','already_processed','missing','conflicts','writing','errors')}
    result.update(output_dir=str(output_dir),checked_at=now(),busy=False)
    try:
        index=defaultdict(list)
        output_dir=Path(output_dir)
        if output_dir.is_dir():
            for path in output_dir.rglob('*.txt'):
                index[path.name.casefold()].append(path)
        with _connection(db_connect) as db:
            ids=effective_ids_fn(db)
            # An unlinked recording may need its existing TXT solely to identify
            # a unique respondent name. evaluate() will link it only to a
            # canonical effective case; recordings linked outside that scope
            # remain excluded from synchronization and audit results.
            audios=[dict(a) for a in db.execute('SELECT * FROM audios') if not str(dict(a).get('exclusion_reason') or '').startswith('AUTO_DUPLICADO:') and (a['survey_id'] in ids or not a['survey_id']) and (audio_ids is None or a['id'] in audio_ids)]
            prior_meta={}
            for row in db.execute('SELECT key,value FROM settings WHERE key LIKE ?', (META_PREFIX+'%',)):
                try:prior_meta[row['key'][len(META_PREFIX):]]=json.loads(row['value'])
                except (ValueError,TypeError):continue
        for audio in audios:
            name=audio['filename']
            meta={'checked_at':result['checked_at']}
            try:
                candidates=index.get((Path(name).name+'.txt').casefold(),[])
                previous=prior_meta.get(audio['id'],{})
                try:old=' '.join(x.get('text','') for x in json.loads(audio.get('transcript') or '[]')).strip()
                except (ValueError,TypeError):old=''
                old_digest=hashlib.sha256(old.encode('utf-8')).hexdigest()
                if len(candidates)==1 and audio['transcript_state']=='completada' and previous.get('status') in ('imported','updated','already_processed') and previous.get('source')==str(candidates[0]) and previous.get('normalized_text_sha256')==old_digest:
                    stat=candidates[0].stat()
                    if previous.get('source_mtime_ns')==stat.st_mtime_ns and previous.get('source_size')==stat.st_size:
                        meta.update(previous,status='already_processed',checked_at=result['checked_at'])
                        result['already_processed'].append(name)
                        with _connection(db_connect) as db:
                            db.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(META_PREFIX+audio['id'],json.dumps(meta,ensure_ascii=False)))
                        continue
                texts=[]
                for path in candidates:
                    before=path.stat()
                    raw=path.read_bytes()
                    after=path.stat()
                    if (before.st_mtime_ns,before.st_size)!=(after.st_mtime_ns,after.st_size) or time.time()-after.st_mtime<2:
                        meta['status']='writing';break
                    texts.append((path,raw.decode('utf-8-sig').strip(),hashlib.sha256(raw).hexdigest(),after))
                if meta.get('status')=='writing':
                    result['writing'].append(name)
                elif not candidates or not texts or not texts[0][1]:
                    meta['status']='missing_output';result['missing'].append(name)
                elif len({t[1] for t in texts})>1:
                    meta['status']='conflict';result['conflicts'].append(name)
                else:
                    path,text,digest,stat=texts[0]
                    meta.update(source=str(path),sha256=digest,source_mtime=stat.st_mtime,source_mtime_ns=stat.st_mtime_ns,source_size=stat.st_size,normalized_text_sha256=hashlib.sha256(text.encode('utf-8')).hexdigest(),chars=len(text))
                    try:
                        old=' '.join(x.get('text','') for x in json.loads(audio.get('transcript') or '[]')).strip()
                    except (ValueError,TypeError):
                        old=''
                    if old==text and audio['transcript_state']=='completada':
                        meta['status']='already_processed';result['already_processed'].append(name)
                    else:
                        changed=audio['transcript_state']=='completada' and bool(old)
                        segments=[{'start':None,'end':None,'text':text,'speaker_role':'Sin atribución suficiente','role_basis':'TXT externo sin tiempos ni hablantes confirmados'}]
                        # Keep explicit exclusions. Changed evidence must be reviewed again.
                        review=audio['review_state'] if audio['review_state']=='Excluido' else ('Revisar' if changed else 'Pendiente')
                        with _connection(db_connect) as db:
                            db.execute("UPDATE audios SET transcript=?,transcript_state='completada',transcript_error='',review_state=?,updated_at=? WHERE id=?",(json.dumps(segments,ensure_ascii=False),review,now(),audio['id']))
                            evaluate(db,audio['id'])
                            log(db,audio['id'],'transcripcion_actualizada_desde_txt' if changed else 'transcripcion_importada_comando_externo',{'archivo':path.name,'chars':len(text),'sha256':digest,'timestamps':False})
                        meta['status']='updated' if changed else 'imported'
                        result['updated' if changed else 'imported'].append({'id':audio['id'],'filename':name,'chars':len(text)})
            except (OSError,UnicodeError) as exc:
                meta.update(status='error',error=str(exc));result['errors'].append({'filename':name,'error':str(exc)})
            with _connection(db_connect) as db:
                db.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(META_PREFIX+audio['id'],json.dumps(meta,ensure_ascii=False)))
        with _connection(db_connect) as db:
            db.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',('transcription_sync_last',json.dumps(result,ensure_ascii=False)))
        return result
    finally:
        _lock.release()


def start_worker(sync, interval=15):
    global _started
    if _started:return
    _started=True
    def loop():
        while True:
            time.sleep(interval)
            try:sync()
            except Exception as exc:print('Sincronización TXT pendiente: '+str(exc),flush=True)
            time.sleep(interval)
    threading.Thread(target=loop,name='sync-existing-txt',daemon=True).start()
