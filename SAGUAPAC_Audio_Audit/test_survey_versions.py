import json
import sqlite3
import unittest
from unittest.mock import patch
import app
from survey_versions import consolidate_versions,ACTIVE


class SurveyVersionTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.db.row_factory=sqlite3.Row
        with patch.object(app,'db_connect',return_value=self.db):app.init_db()

    def tearDown(self):self.db.close()

    def add(self,sid,answer='A',revision='',identity='uuid-one'):
        self.db.execute('INSERT INTO surveys(id,data_json,imported_at) VALUES(?,?,?)',(sid,json.dumps({'kobo_uuid':identity,'P1':answer,'revision':revision}),app.now()))

    def test_export_metadata_differences_archive_copies_without_deleting(self):
        self.add('uuid-one');self.add('uuid-one:2',revision='Revisar')
        self.assertEqual(consolidate_versions(self.db,app.log_event,app.now),1)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM surveys').fetchone()[0],2)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM surveys WHERE '+ACTIVE).fetchone()[0],1)
        self.assertEqual(consolidate_versions(self.db,app.log_event,app.now),1)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM audit_log WHERE action='copia_exportada_encuesta_archivada'").fetchone()[0],1)

    def test_different_responses_are_not_merged(self):
        self.add('uuid-one');self.add('uuid-one:2',answer='B')
        self.assertEqual(consolidate_versions(self.db,app.log_event,app.now),0)

    def test_changed_response_reactivates_archived_version(self):
        self.add('uuid-one');self.add('uuid-one:2')
        consolidate_versions(self.db,app.log_event,app.now)
        self.db.execute("UPDATE surveys SET data_json=? WHERE id='uuid-one:2'",(json.dumps({'kobo_uuid':'uuid-one','P1':'B','revision':''}),))
        self.assertEqual(consolidate_versions(self.db,app.log_event,app.now),0)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM surveys WHERE '+ACTIVE).fetchone()[0],2)


if __name__=='__main__':unittest.main()
