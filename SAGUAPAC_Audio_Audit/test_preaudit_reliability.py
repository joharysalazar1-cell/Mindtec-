import unittest
from preaudit_reliability import preliminary_reliability


class PreauditReliabilityTests(unittest.TestCase):
    def audio(self,items,**extra):
        return dict({'review_state':'Pendiente','link_state':'coincidencia_telefono','transcript_state':'completada','comparison':items},**extra)

    def check(self,field,result):
        return {'field':field,'result':result,'evidence':{'fragment':'Respuesta audible'} if result!='sin_evidencia' else None}

    def test_confirmed_ratio_over_all_controls(self):
        result=preliminary_reliability([self.audio([self.check('P1','coincide'),self.check('P2','sin_evidencia')])])
        self.assertEqual(result['percent'],50)
        self.assertEqual(result['total'],2)

    def test_repeated_field_counts_once_and_conflict_never_confirms(self):
        recordings=[self.audio([self.check('P1','coincide')]),self.audio([self.check('P1','coincide')])]
        self.assertEqual(preliminary_reliability(recordings)['total'],1)
        recordings.append(self.audio([self.check('P1','discrepancia')]))
        result=preliminary_reliability(recordings)
        self.assertEqual(result['percent'],0)
        self.assertEqual(result['discrepancies'],1)

    def test_missing_audio_and_pending_text_not_evaluable(self):
        self.assertIsNone(preliminary_reliability([])['percent'])
        pending=self.audio([self.check('P1','coincide')],transcript_state='pendiente')
        self.assertIsNone(preliminary_reliability([pending])['percent'])

    def test_uncertain_unlinked_and_dismissed_do_not_confirm(self):
        possible=self.audio([self.check('P1','posible_coincidencia')])
        self.assertEqual(preliminary_reliability([possible])['percent'],0)
        unlinked=self.audio([self.check('P1','coincide')],link_state='multiples_encuestas')
        self.assertEqual(preliminary_reliability([unlinked])['percent'],0)
        dismissed=self.audio([self.check('P1','coincide')],exclusion_reason='AUTO_DUPLICADO:id')
        self.assertIsNone(preliminary_reliability([dismissed])['percent'])


if __name__=='__main__':unittest.main()
