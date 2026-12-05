"""CSV por encuesta: conserva respuestas y añade controles de auditoría."""
import csv
import io
import json
import zipfile
import math
from xml.sax.saxutils import escape


def analysis_ready(case):
    summary=case.get('recordings_summary',{})
    return case.get('review_state')=='Validado' and summary.get('all_validated',False) and not summary.get('conflicts',0)


def build_analysis_csv(data, approved_only=False):
    cases=[c for c in data['matrix_cases'] if not approved_only or analysis_ready(c)]
    keys=list(dict.fromkeys(key for c in data['matrix_cases'] for key in c.get('answers',{})))
    metadata=['audit_survey_id','audit_kobo_id','audit_estado_revision','audit_lista_analisis',
              'audit_flagged','audit_num_grabaciones','audit_num_transcritas','audit_cobertura_evidencia_pct',
              'audit_conflictos','audit_grabaciones_json','audit_estados_grabaciones_json','audit_incidencias_json',
              'audit_estado_caso','audit_responsable','audit_fecha_decision','audit_motivo_decision','audit_evidencia_sha256','audit_confiabilidad_previa_pct','audit_controles_confirmados','audit_controles_auditables','audit_estado_audio']
    out=io.StringIO(newline='')
    writer=csv.writer(out)
    writer.writerow(metadata+['respuesta__'+k for k in keys])
    for case in cases:
        summary=case.get('recordings_summary',{})
        issues=case.get('survey_audit',{}).get('issues',[])
        audios=case.get('audios',[])
        writer.writerow([case['survey_id'],case.get('kobo_record_id',''),case.get('review_state','Pendiente'),
            int(analysis_ready(case)),int(case.get('survey_audit',{}).get('flagged',False)),len(audios),
            summary.get('transcribed',0),case.get('documentary_reliability') if case.get('documentary_reliability') is not None else '',
            summary.get('conflicts',0),json.dumps([a['filename'] for a in audios],ensure_ascii=False),
            json.dumps([{'audio_id':a['id'],'revision':a.get('review_state'),'transcripcion':a.get('transcript_state'),
                         'motivo_exclusion':a.get('exclusion_reason','')} for a in audios],ensure_ascii=False),
            json.dumps(issues,ensure_ascii=False),case.get('case_workflow_status',''),
            (case.get('case_decision') or {}).get('actor',''),(case.get('case_decision') or {}).get('at',''),
            (case.get('case_decision') or {}).get('note',''),(case.get('case_decision') or {}).get('fingerprint',''),
            (case.get('preaudit_reliability') or {}).get('percent',''),(case.get('preaudit_reliability') or {}).get('confirmed',''),
            (case.get('preaudit_reliability') or {}).get('total',''),(case.get('audio_presence') or {}).get('status','')]+[case['answers'].get(k,'') for k in keys])
    return '\ufeff'+out.getvalue()


def analysis_table(data, approved_only=False):
    return list(csv.reader(io.StringIO(build_analysis_csv(data, approved_only).lstrip('\ufeff'))))


def build_analysis_json(data, approved_only=False):
    table=analysis_table(data,approved_only)
    cases={c['survey_id']:c for c in data['matrix_cases']}
    records=[]
    for row in table[1:]:
        record=dict(zip(table[0],row))
        case=cases[record['audit_survey_id']]
        for key,value in case.get('answers',{}).items():
            record['respuesta__'+key]=value
        for key in ('audit_grabaciones_json','audit_estados_grabaciones_json','audit_incidencias_json'):
            record[key]=json.loads(record[key])
        records.append(record)
    return json.dumps({'approved_only':approved_only,'count':len(records),'columns':table[0],'records':records},ensure_ascii=False,indent=2)


def build_analysis_xlsx(data, approved_only=False):
    table=analysis_table(data,approved_only)
    cases={c['survey_id']:c for c in data['matrix_cases']}
    def column(index):
        name=''
        while index:
            index,remainder=divmod(index-1,26)
            name=chr(65+remainder)+name
        return name
    rows=[]
    for index,values in enumerate(table,1):
        cells=[]
        for col,value in enumerate(values,1):
            key=table[0][col-1]
            original=cases[values[0]].get('answers',{}).get(key[len('respuesta__'):]) if index>1 and key.startswith('respuesta__') else None
            if type(original) in (int,float) and math.isfinite(original):
                cells.append(f'<c r="{column(col)}{index}" t="n"><v>{original}</v></c>')
                continue
            # Inline strings preserve codes, leading zeroes and formula-like answers.
            clean=''.join(c for c in value if c in '\t\n\r' or ord(c)>=32)
            cells.append(f'<c r="{column(col)}{index}" t="inlineStr"><is><t xml:space="preserve">{escape(clean)}</t></is></c>')
        rows.append(f'<row r="{index}">'+''.join(cells)+'</row>')
    sheet='<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" state="frozen"/></sheetView></sheetViews><sheetData>'+''.join(rows)+'</sheetData></worksheet>'
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
        archive.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        archive.writestr('xl/workbook.xml','<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Encuestas auditadas" sheetId="1" r:id="rId1"/></sheets></workbook>')
        archive.writestr('xl/_rels/workbook.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        archive.writestr('xl/worksheets/sheet1.xml',sheet)
    return output.getvalue()
