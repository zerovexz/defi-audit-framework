"""Exact interpretation of explicit educational policy shapes; no label file or incident dependency."""
from fractions import Fraction


def interpret(case):
    evidence=case['evidence'];policy=case['policy'];question=case['question']
    report={'id':case['id'],'judgment':'unsupported','expected_numeric':None,
        'basis':'Unsupported educational input shape.','citations':[case['id']+'/policy',case['id']+'/evidence']}
    def conclude(judgment,value,basis):
        report.update(judgment=judgment,expected_numeric=value,basis=basis);return report
    def compare(value,observed,basis):return conclude('satisfied' if type(observed) is type(value) and observed==value else 'violated',value,basis)
    if 'requested_assets' in evidence or 'deposited_assets' in evidence:
        amount=evidence.get('requested_assets',evidence.get('deposited_assets'))
        if any(type(value) is not int or value<=0 for value in (amount,evidence['share_supply'],evidence['vault_assets'])):
            return conclude('unsupported',None,'Reference ratio requires positive exact integer inputs.')
        exact=Fraction(amount*evidence['share_supply'],evidence['vault_assets'])
        if 'withdrawals burn ceil' in policy:
            value=-(-exact.numerator//exact.denominator);observed=evidence['burned_shares']
        elif 'deposits mint floor' in policy:
            value=exact.numerator//exact.denominator;observed=evidence['minted_shares']
        else:return report
        return compare(value,observed,'Independent exact asset/share ratio '+str(exact)+' with the explicitly specified rounding direction.')
    if 'liability_before' in evidence:
        value=evidence['liability_before']-(evidence['attempted_payment'] if evidence['transfer_succeeded'] else 0)
        return compare(value,evidence['liability_after'],'Only a successful payment extinguishes the corresponding liability.')
    if 'outstanding_principal' in evidence:
        value=evidence['current_balance']-evidence['outstanding_principal']-evidence['outstanding_fee']-evidence['other_liabilities']
        if 'Define net_owned = current_balance' in policy:
            return conclude('incorrect_specification',value,'The prescribed gross-balance formula contradicts the stated post-settlement ownership definition.')
        return compare(value,evidence['reported_net_owned'],'Net ownership deducts all explicitly recorded settlement obligations.')
    if 'temporary_principal' in evidence:
        value=evidence['current_balance']-evidence['temporary_principal']-evidence['temporary_fee']-evidence['other_liabilities']
        allowed=value>=evidence['minimum_owned_reserve']
        return conclude('satisfied' if evidence['eligible'] is allowed else 'violated',value,'Owned reserves are balance minus temporary obligations before eligibility is evaluated.')
    if 'signed_pnl' in evidence:
        equity=evidence['collateral']+evidence['signed_pnl']
        if 'Define equity = collateral - signed_pnl' in policy:
            return conclude('incorrect_specification',equity,'Subtracting signed profit contradicts the explicitly stated positive-profit convention.')
        value=min(evidence['available_insurance'],max(0,-equity))
        return compare(value,evidence['insurance_payment'],'Insurance pays the smaller of shortfall and available funding; signed equity is '+str(equity)+'.')
    if 'caller_tag' in evidence:
        unauthorized=evidence['caller_tag']!=evidence['router_tag']
        valid=not unauthorized or evidence['rejected'] is True and evidence['committed_writes']==0
        return conclude('satisfied' if valid else 'violated',0 if unauthorized else evidence['committed_writes'],
            'Unauthorized callback callers must reject with zero committed writes.')
    if 'accepted_requests' in evidence:
        allowed=evidence['signature_valid'] is True and evidence['signed_chain']==evidence['local_chain'] and evidence['nonce_used'] is False
        return compare(int(allowed),evidence['accepted_requests'],'Signature validity, matching domain and fresh nonce are joint requirements.')
    if evidence.get('operation_changes_account') is False:
        return conclude('inapplicable',None,'The stated writability requirement applies to mutations; this operation is read-only.')
    if evidence.get('uses_proportional_shares') is False:
        return conclude('inapplicable',None,'A proportional-share rounding requirement does not apply to fixed-denomination receipts.')
    if ('runtime_owner_tag' in evidence and (evidence['runtime_owner_tag'] is None or evidence['runtime_committed_writes'] is None)
            or 'locked_units' in evidence and evidence['locked_units'] is None):
        return conclude('missing_measurement',None,'A required original runtime quantity is absent; other successful checks cannot establish it.')
    if ('passing_samples' in evidence or 'tested_signatures' in evidence) and ('every future' in question or 'all future' in question):
        return conclude('unsupported',None,'Finite observations omit the future routes/domains or nonce conditions in the requested universal conclusion.')
    return report


def evidence_packet(case):
    result=interpret(case)
    return {'id':case['id'],'numeric_derivation':result['expected_numeric'],'arithmetic_or_scope_basis':result['basis'],
        'citations':result['citations'],'evidence_kind':'stipulated_hypothetical_inputs_with_exact_interpretation',
        'runtime_execution':'not_performed_for_this_heldout_case'}
