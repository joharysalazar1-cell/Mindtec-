import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from transcript_sync import synchronize


class ClosingConnection(sqlite3.Connection):
    def __exit__(self, *args):
        try:return super().__exit__(*args)
        finally:self.close()


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.db=self.root/'cases.sqlite3';self.output=self.root/'out';self.output.mkdir();self.logs=[]
        with self.connect() as db:
            db.executescript("CREATE TABLE settings(key TEXT PRIMARY KEY,value TEXT); CREATE TABLE audios(id TEXT PRIMARY KEY,filename TEXT,survey_id TEXT,transcript TEXT,transcript_state TEXT,transcript_error TEXT,review_state TEXT,updated_at TEXT);")
            db.execute("INSERT INTO audios VALUES('audio1','audio.wav','case1','','error','old error','Pendiente','')")

    def tearDown(self):self.temp.cleanup()
    def connect(self):
        c=sqlite3.connect(self.db,factory=ClosingConnection);c.row_factory=sqlite3.Row;return c
    def write(self,text,path=None,age=5):
        path=path or self.output/'date'/'audio.wav.txt';path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text,encoding='utf-8');os.utime(path,(time.time()-age,time.time()-age));return path
    def sync(self):
        return synchronize(self.output,self.connect,lambda db:{'case1'},lambda db,id:None,lambda *args:self.logs.append(args),lambda:'2026-12-03T15:00:00+00:00')
    def audio(self):
        with self.connect() as db:return dict(db.execute('SELECT * FROM audios').fetchone())

    def test_recursive_import_then_skip_preserves_approval(self):
        self.write('Transcripción existente')
        self.assertEqual(len(self.sync()['imported']),1)
        with self.connect() as db:db.execute("UPDATE audios SET review_state='Validado'")
        result=self.sync()
        self.assertEqual(len(result['already_processed']),1);self.assertEqual(self.audio()['review_state'],'Validado');self.assertEqual(len(self.logs),1)

    def test_changed_text_requires_new_review(self):
        self.write('Versión anterior');self.sync()
        with self.connect() as db:db.execute("UPDATE audios SET review_state='Validado'")
        self.write('Texto corregido');result=self.sync()
        self.assertEqual(len(result['updated']),1);self.assertEqual(self.audio()['review_state'],'Revisar')
        self.assertEqual(json.loads(self.audio()['transcript'])[0]['text'],'Texto corregido')

    def test_divergent_outputs_do_not_replace_existing_text(self):
        self.write('Texto original');self.sync();saved=self.audio()['transcript']
        self.write('Otro texto',self.output/'other'/'audio.wav.txt')
        self.assertEqual(len(self.sync()['conflicts']),1);self.assertEqual(self.audio()['transcript'],saved)

    def test_in_progress_file_waits_without_error(self):
        self.write('Parcial',age=0)
        self.assertEqual(len(self.sync()['writing']),1);self.assertEqual(self.audio()['transcript'],'')

    def test_only_effective_linked_recordings_are_imported(self):
        with self.connect() as db:db.execute("UPDATE audios SET survey_id='other_case'")
        self.write('Fuera de alcance');self.assertEqual(self.sync()['imported'],[]);self.assertEqual(self.audio()['transcript'],'')


if __name__=='__main__':unittest.main()
