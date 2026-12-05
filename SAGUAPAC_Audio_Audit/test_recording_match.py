import json
import unittest
from datetime import datetime
from recording_match import calendar_day, match_recording, recording_ratio
from app import auto_associate_audio


class RecordingMatchTests(unittest.TestCase):
    def survey(self,sid,start):
        return {'id':sid,'phone_key':'60000001','data_json':json.dumps({'start':start})}

    def test_phone_and_day_resolve_multiple_interviews(self):
        candidates=[self.survey('a','2026-12-01'),self.survey('b','2026-12-02')]
        result=match_recording({'phone':'60000001','recorded_at':'20261202T120000'},candidates)
        self.assertEqual(result['survey_id'],'b')

    def test_same_day_ambiguity_is_never_guessed(self):
        candidates=[self.survey('a','2026-12-01'),self.survey('b','2026-12-01')]
        result=match_recording({'phone':'60000001','recorded_at':'20261201T120000'},candidates)
        self.assertIsNone(result['survey_id'])
        self.assertEqual(result['status'],'ambiguo')

    def test_different_day_and_missing_date_never_match(self):
        for date in ('20261202T120000','','20261332T120000'):
            result=match_recording({'phone':'60000001','recorded_at':date},[self.survey('a','2026-12-01')])
            self.assertIsNone(result['survey_id'])

    def test_excel_serial_and_local_timezone(self):
        serial=(datetime(2026,12,1)-datetime(1899,12,30)).days
        self.assertEqual(calendar_day(str(serial)+'.75'),'2026-12-01')
        self.assertEqual(calendar_day('2026-12-02T01:00:00Z'),'2026-12-01')

    def test_several_recordings_can_match_same_case(self):
        for date in ('20261201T120000','20261201T123000'):
            result=match_recording({'phone':'60000001','recorded_at':date},[self.survey('a','2026-12-01')])
            self.assertEqual(result['survey_id'],'a')

    def test_manual_links_untouched_without_database_access(self):
        self.assertFalse(auto_associate_audio(None,{'link_state':'asociacion_manual'}))

    def test_ratio_explains_each_criterion(self):
        survey=self.survey('a','2026-12-01')
        full=recording_ratio({'phone':'+59160000001','recorded_at':'20261201T120000'},survey)
        self.assertEqual((full['percent'],full['matched'],full['total']),(100,2,2))
        partial=recording_ratio({'phone':'60000001','recorded_at':'20261202T120000'},survey)
        self.assertEqual(partial['percent'],50)
        missing=recording_ratio({'phone':'60000001','recorded_at':''},survey)
        self.assertEqual(missing['percent'],50)
        self.assertFalse(missing['checks'][1]['available'])
        wrong=match_recording({'phone':'60000002','recorded_at':'20261201T120000'},[survey])
        self.assertIsNone(wrong['survey_id'])


if __name__=='__main__':unittest.main()
