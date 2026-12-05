import json
import sqlite3
import unittest
from unittest.mock import patch
import app


class DurationRuleTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.row_factory=sqlite3.Row
        with patch.object(app,'db_connect',return_value=self.db):app.init_db()

    def tearDown(self):self.db.close()

    def audio(self,sid,seconds,state='normal'):
        self.db.execute('INSERT INTO audios(id,filename,stored_path,file_hash,duration_s,audio_state,review_state,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)',
                        (sid,sid+'.wav','unused',sid,seconds,state,'Validado',app.now(),app.now()))
        app.evaluate_audio(self.db,sid)
        return self.db.execute('SELECT * FROM audios WHERE id=?',(sid,)).fetchone()

    def test_exact_boundary_and_no_upper_limit(self):
        short=self.audio('short',389.99)
        self.assertGreaterEqual(short['risk_score'],25)
        self.assertTrue(any('390 s' in r for r in json.loads(short['risk_reasons'])))
        for index,seconds in enumerate((390,480,606,1800)):
            row=self.audio(str(index),seconds,'supera_objetivo')
            self.assertEqual(row['risk_score'],0)
            self.assertEqual(row['audio_state'],'normal')
            self.assertEqual(row['review_state'],'Validado')
            self.assertEqual(json.loads(row['risk_reasons']),[])

    def test_quality_alerts_remain_separate(self):
        row=self.audio('quality',606,'saturado')
        reasons=json.loads(row['risk_reasons'])
        self.assertTrue(any('Calidad tecnica' in r for r in reasons))
        self.assertFalse(any('Duracion' in r for r in reasons))

    def test_unknown_duration_not_assumed_short(self):
        row=self.audio('unknown',None,'requiere_revision_tecnica')
        self.assertEqual(row['risk_score'],0)

    def test_existing_alert_recalculated_once(self):
        self.audio('long',606)
        self.db.execute("UPDATE audios SET audio_state='supera_objetivo',risk_score=20,risk_reasons='[\"old duration flag\"]' WHERE id='long'")
        app.refresh_duration_rule(self.db)
        row=self.db.execute("SELECT * FROM audios WHERE id='long'").fetchone()
        self.assertEqual(row['risk_score'],0)
        self.assertEqual(json.loads(row['risk_reasons']),[])
        app.refresh_duration_rule(self.db)
        count=self.db.execute("SELECT COUNT(*) FROM audit_log WHERE action='regla_duracion_actualizada'").fetchone()[0]
        self.assertEqual(count,1)


if __name__=='__main__':unittest.main()
