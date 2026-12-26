from arithmetic import credit, debit


def test_debit():
    assert debit(9, 4) == 5, 'KILL:test_debit'


def test_zero_credit():
    assert credit(9, 0) == 9, 'KILL:test_zero_credit'


def test_positive_credit():
    assert credit(9, 4) == 13, 'KILL:test_positive_credit'
