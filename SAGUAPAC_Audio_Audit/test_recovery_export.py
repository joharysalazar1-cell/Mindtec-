import csv
import io
import unittest
from unittest.mock import patch
import app


class Handler(app.Handler):
    def __init__(self):self.path='/api/export.recovery.csv';self.wfile=io.BytesIO();self.headers_sent={}
    def send_response(self,status):self.status=status
    def send_header(self,key,value):self.headers_sent[key]=value
    def end_headers(self):pass


class RecoveryExportTests(unittest.TestCase):
    def test_only_missing_files_export_with_traceability(self):
        data={'matrix_cases':[
            {'survey_id':'one','kobo_record_id':'432','phone':'00123456','interview_date':'2026-12-01','answers':{'username':'ana','nombre_entrevistado':'Persona'},'audio_presence':{'available':0,'associated_active':1,'missing_files':1}},
            {'survey_id':'two','answers':{},'audio_presence':{'available':1,'associated_active':1,'missing_files':0}}]}
        handler=Handler()
        with patch.object(app,'get_data',return_value=data):handler.do_GET()
        rows=list(csv.DictReader(io.StringIO(handler.wfile.getvalue().decode('utf-8-sig'))))
        self.assertEqual(handler.status,200)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['survey_id'],'one')
        self.assertEqual(rows[0]['telefono'],'00123456')
        self.assertEqual(rows[0]['encuestador'],'ana')
        self.assertIn('attachment',handler.headers_sent['Content-Disposition'])


if __name__=='__main__':unittest.main()
