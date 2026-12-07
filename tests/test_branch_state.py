"""The State column in Excel exports: the state written in the branch name wins."""
from types import SimpleNamespace

from app.utils import branch_state


def b(name, state=''):
    return SimpleNamespace(name=name, state=state)


def test_state_from_bracket_in_name_beats_wrong_state_field():
    assert branch_state(b('AMRELI (GUJARAT)', 'Rajasthan')) == 'Gujarat'
    assert branch_state(b('SATNA (MP)', '')) == 'Madhya Pradesh'
    assert branch_state(b('KHATEGAON ( MP )', 'Rajasthan')) == 'Madhya Pradesh'


def test_falls_back_to_state_field_when_name_has_no_state():
    assert branch_state(b('UNKNOWN CITY', 'MP')) == 'Madhya Pradesh'
    assert branch_state(b('JODHPUR', 'Rajasthan')) == 'Rajasthan'


def test_blank_when_nothing_known_and_no_branch():
    assert branch_state(b('Nowhere Town', '')) == ''
    assert branch_state(None) == ''


def test_sheet_is_the_source_of_truth():
    # Book1 says Gujarat, even though the name has no state and the field is wrong
    assert branch_state(b('AHMEDABAD', 'Rajasthan')) == 'Gujarat'
    assert branch_state(b('JAIPUR HO', 'MP')) == 'Rajasthan'
    assert branch_state(b('KHATEGAON ( MP )', 'Rajasthan')) == 'Madhya Pradesh'
    assert branch_state(b('Ahilyanagar', '')) == 'Maharastra'
