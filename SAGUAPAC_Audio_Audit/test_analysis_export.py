import csv
import io
import unittest
import json
import zipfile
import xml.etree.ElementTree as ET
from analysis_export import build_analysis_csv, build_analysis_json, build_analysis_xlsx


class AnalysisExportTests(unittest.TestCase):
    def case(self, sid, ready=False):
        return {'survey_id':sid,'kobo_record_id':sid,'answers':{'P1':'Sí, "claro"\nSegunda línea','P2':'','telefono':'00123456'},
            'review_state':'Validado' if ready else 'Pendiente','recordings_summary':{'all_validated':ready,'transcribed':2 if ready else 0,'conflicts':0},
            'survey_audit':{'flagged':False,'issues':[]},'documentary_reliability':None,
            'audios':[{'id':sid+'a','filename':'a.wav','review_state':'Validado' if ready else 'Pendiente','transcript_state':'completada' if ready else 'pendiente'},
                      {'id':sid+'b','filename':'b.wav','review_state':'Validado' if ready else 'Pendiente','transcript_state':'completada' if ready else 'pendiente'}]}

    def rows(self, data, **kwargs):
        return list(csv.DictReader(io.StringIO(build_analysis_csv(data,**kwargs).lstrip('\ufeff'))))

    def test_one_row_per_survey_and_roundtrip_original_values(self):
        result=self.rows({'matrix_cases':[self.case('1'),self.case('2')]})
        self.assertEqual(len(result),2)
        self.assertEqual(result[0]['audit_num_grabaciones'],'2')
        self.assertEqual(result[0]['respuesta__P1'],'Sí, "claro"\nSegunda línea')
        self.assertEqual(result[0]['respuesta__P2'],'')
        self.assertEqual(result[0]['respuesta__telefono'],'00123456')
        self.assertEqual(result[0]['audit_cobertura_evidencia_pct'],'')

    def test_ready_export_excludes_pending_and_conflicting_cases(self):
        ready,pending,conflict=self.case('1',True),self.case('2'),self.case('3',True)
        conflict['recordings_summary']['conflicts']=1
        result=self.rows({'matrix_cases':[ready,pending,conflict]},approved_only=True)
        self.assertEqual([r['audit_survey_id'] for r in result],['1'])
        self.assertEqual(result[0]['audit_lista_analisis'],'1')

    def test_empty_ready_export_keeps_headers(self):
        data={'matrix_cases':[self.case('1')]}
        raw=build_analysis_csv(data,approved_only=True)
        self.assertIn('respuesta__P1',raw)
        self.assertEqual(self.rows(data,approved_only=True),[])

    def test_json_preserves_original_types_and_ready_scope(self):
        ready=self.case('1',True)
        ready['answers']['numeric']=3
        data={'matrix_cases':[ready,self.case('2')]}
        result=json.loads(build_analysis_json(data,True))
        self.assertEqual(result['count'],1)
        row=result['records'][0]
        self.assertEqual(row['respuesta__numeric'],3)
        self.assertEqual(row['respuesta__telefono'],'00123456')
        self.assertEqual(len(row['audit_grabaciones_json']),2)

    def test_xlsx_valid_package_one_row_per_case_and_literal_answers(self):
        ready=self.case('1',True)
        ready['answers'].update(numeric=3,formula='=1+1')
        data={'matrix_cases':[ready,self.case('2')]}
        with zipfile.ZipFile(io.BytesIO(build_analysis_xlsx(data,True))) as archive:
            self.assertIsNone(archive.testzip())
            for name in archive.namelist():ET.fromstring(archive.read(name))
            sheet=ET.fromstring(archive.read('xl/worksheets/sheet1.xml'))
        ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
        rows=sheet.findall('s:sheetData/s:row',ns)
        self.assertEqual(len(rows),2)
        self.assertIn('00123456',[t.text for t in rows[1].findall('.//s:t',ns)])
        self.assertIn('=1+1',[t.text for t in rows[1].findall('.//s:t',ns)])
        self.assertEqual(len(sheet.findall('.//s:f',ns)),0)
        self.assertEqual(len(rows[1].findall('s:c[@t="n"]',ns)),1)

    def test_empty_ready_formats(self):
        data={'matrix_cases':[self.case('1')]}
        self.assertEqual(json.loads(build_analysis_json(data,True))['records'],[])
        with zipfile.ZipFile(io.BytesIO(build_analysis_xlsx(data,True))) as archive:
            sheet=ET.fromstring(archive.read('xl/worksheets/sheet1.xml'))
            self.assertEqual(len(sheet.findall('.//{*}row')),1)


if __name__=='__main__':
    unittest.main()
