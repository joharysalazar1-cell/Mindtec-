"""Preliminary documentary index: confirmed controls / all auditable controls."""


def preliminary_reliability(recordings):
    active=[a for a in recordings if a.get('review_state')!='Excluido' and not str(a.get('exclusion_reason','')).startswith('AUTO_DUPLICADO:')]
    fields={}
    transcribed=0
    for audio in active:
        complete=audio.get('transcript_state')=='completada'
        transcribed+=complete
        linked=audio.get('link_state') in ('coincidencia_telefono','coincidencia_nombre','asociacion_manual')
        for comparison in audio.get('comparison',[]):
            key=comparison.get('field') or comparison.get('label')
            if not key:continue
            results=fields.setdefault(key,set())
            if complete and linked and (comparison.get('evidence') or {}).get('fragment'):
                results.add(comparison.get('result'))
    confirmed=sum('coincide' in r and 'discrepancia' not in r for r in fields.values())
    covered=sum(bool(r & {'coincide','posible_coincidencia','discrepancia'}) for r in fields.values())
    discrepancies=sum('discrepancia' in r for r in fields.values())
    evaluated=bool(active and transcribed and fields)
    return {'percent':round(100*confirmed/len(fields),1) if evaluated else None,'confirmed':confirmed,'total':len(fields),
            'with_evidence':covered,'discrepancies':discrepancies,'active_recordings':len(active),'transcribed_recordings':transcribed,
            'method':'controles_confirmados_v1','meaning':'Controles confirmados con evidencia / controles auditables. No es probabilidad de veracidad ni aprobacion.'}
