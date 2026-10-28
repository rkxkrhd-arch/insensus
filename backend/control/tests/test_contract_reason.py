# test_contract_reason.py: floor.Reason 과 contract.EndReason 의 값이 같은가 (S15P31E111-114)
#
# contract/ 는 control/ 을 import 하지 않아서 사유 값을 옮겨 적었다. 한쪽만 바뀌면 여기서 걸린다.
# A 는 EndReason(reason.value) 로 옮긴다. 값이 하나라도 다르면 그 자리에서 ValueError 가 난다.

from contract.events import EndReason
from control.floor import Reason


def test_same_values():
    assert {r.value for r in Reason} == {r.value for r in EndReason}


def test_converts_by_value():
    for r in Reason:
        assert EndReason(r.value).name == r.name
