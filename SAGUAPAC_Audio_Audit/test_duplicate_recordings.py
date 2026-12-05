import sqlite3
import unittest
from unittest.mock import patch
import app
from duplicate_recordings import dismiss_duplicates


class DuplicateTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.db.row_factory=sqlite3.Row
        with patch.object(app,'db_connect',return_value=self.db):app.init_db()

    def tearDown(self):self.db.close()

    def add(self,sid,digest,state='Pendiente',survey='case'):
        self.db.execute('INSERT INTO audios(id,filename,stored_path,file_hash,review_state,survey_id,audio_state,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)',(sid,sid+'.wav','unused',digest,state,survey,'normal','old','old'))

    def test_keep_reviewed_copy_distinct_recordings_and_history(self):
        self.add('a','hash1');self.add('b','hash1','Validado');self.add('c','hash2')
        result=dismiss_duplicates(self.db,{'case'},app.log_event,app.now)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['canonical_id'],'b')
        rows={r['id']:r for r in self.db.execute('SELECT * FROM audios')}
        self.assertEqual(rows['a']['review_state'],'Excluido')
        self.assertTrue(rows['a']['exclusion_reason'].startswith('AUTO_DUPLICADO:b'))
        self.assertEqual(rows['b']['review_state'],'Validado')
        self.assertEqual(rows['c']['review_state'],'Pendiente')
        self.assertEqual(len(rows),3)
        self.assertEqual(dismiss_duplicates(self.db,{'case'},app.log_event,app.now),[])

    def test_preserve_explicit_exclusions(self):
        self.add('a','hash','Excluido');self.add('b','hash')
        self.assertEqual(dismiss_duplicates(self.db,{'case'},app.log_event,app.now),[])

    def test_prefer_effective_case_without_annulling_surveys(self):
        self.add('a','hash','Pendiente','outside');self.add('b','hash','Pendiente','effective')
        result=dismiss_duplicates(self.db,{'effective'},app.log_event,app.now)
        self.assertEqual(result[0]['canonical_id'],'b')


if __name__=='__main__':unittest.main()
