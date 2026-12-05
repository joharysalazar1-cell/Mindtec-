import json
import sqlite3
import unittest
from unittest.mock import patch
import app
from case_decisions import decide,decision_view,invalidate_changed_decisions


class CaseDecisionTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.db.row_factory=sqlite3.Row
        with patch.object(app,'db_connect',return_value=self.db):app.init_db()
        self.db.execute("INSERT INTO surveys(id,data_json,imported_at) VALUES('case1',?,?)",(json.dumps({'disposicion_final':'completa','P1':'A'}),app.now()))
        self.db.execute("INSERT INTO audios(id,filename,stored_path,file_hash,audio_state,survey_id,transcript,transcript_state,created_at,updated_at) VALUES('audio1','a.wav','local','hash','normal','case1',?,'completada',?,?)",(json.dumps([{'text':'Texto revisado'}]),app.now(),app.now()))
        self.db.commit()

    def tearDown(self):self.db.close()

    def decision(self,action,expected=None):
        with self.db:
            return decide(self.db,'case1',action,'Escucha y contraste documentados','William',expected or decision_view(self.db,'case1')['fingerprint'],app.log_event,app.now)

    def test_approve_and_reopen_preserve_history(self):
        approved=self.decision('approve')
        self.assertEqual(approved['status'],'Listo')
        self.assertEqual(self.db.execute('SELECT review_state FROM audios').fetchone()[0],'Validado')
        self.assertFalse(decision_view(self.db,'case1')['stale'])
        reopened=self.decision('reopen')
        self.assertEqual(reopened['status'],'Revisar')
        events=[json.loads(r[0]) for r in self.db.execute("SELECT details FROM audit_log WHERE action='decision_caso'")]
        self.assertEqual(len(events),2)
        self.assertEqual(events[1]['previous']['status'],'Listo')
        self.assertEqual(events[0]['decision']['actor'],'William')

    def test_reject_preserves_audio_and_survey(self):
        self.assertEqual(self.decision('reject')['status'],'No aprobado')
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM surveys').fetchone()[0],1)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM audios').fetchone()[0],1)

    def test_stale_approval_is_rejected(self):
        token=decision_view(self.db,'case1')['fingerprint']
        self.db.execute("UPDATE audios SET transcript='[{\"text\":\"Otro texto\"}]'");self.db.commit()
        with self.assertRaisesRegex(ValueError,'evidencia cambio'):self.decision('approve',token)

    def test_changed_evidence_reopens_approved_case(self):
        self.decision('approve')
        self.db.execute("UPDATE surveys SET data_json='{\"disposicion_final\":\"completa\",\"P1\":\"B\"}'")
        self.assertTrue(decision_view(self.db,'case1')['stale'])
        with self.db:invalidate_changed_decisions(self.db,app.log_event,app.now)
        self.assertEqual(decision_view(self.db,'case1')['decision']['status'],'Revisar')
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM audit_log WHERE action='caso_reabierto_por_cambio_evidencia'").fetchone()[0],1)

    def test_missing_transcript_and_missing_reason_cannot_approve(self):
        self.db.execute("UPDATE audios SET transcript='[]'");self.db.commit()
        with self.assertRaisesRegex(ValueError,'transcripciones'):self.decision('approve')
        with self.assertRaisesRegex(ValueError,'responsable y motivo'):
            with self.db:decide(self.db,'case1','reject','','',decision_view(self.db,'case1')['fingerprint'],app.log_event,app.now)


if __name__=='__main__':unittest.main()
