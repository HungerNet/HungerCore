from datetime import datetime, timedelta, timezone

import pytest

from hungercore.utils import snapDateTime, snapSchedule


def testSnapDateTimeUsesConfiguredMarksNotTheLargestAsAStep():
    minimum = datetime(2025, 1, 1, 14, 21)

    assert snapDateTime(minimum, [0, 20, 40]) == datetime(2025, 1, 1, 14, 40)


def testSnapDateTimeAdvancesHourAndRespectsSeconds():
    minimum = datetime(2025, 1, 1, 14, 40, 1)

    assert snapDateTime(minimum, [0, 20, 40]) == datetime(2025, 1, 1, 15, 0)


def testSnapDateTimePreservesTimezone():
    minimum = datetime(2025, 1, 1, 14, 21, tzinfo=timezone(timedelta(hours=2)))

    assert snapDateTime(minimum, [0, 20, 40]) == datetime(
        2025, 1, 1, 14, 40, tzinfo=minimum.tzinfo,
    )


@pytest.mark.parametrize('marks', [[], [-1, 30], [0, 60], [True, 30]])
def testSnapDateTimeRejectsInvalidMarks(marks):
    with pytest.raises(ValueError):
        snapDateTime(datetime(2025, 1, 1), marks)


def testSnapScheduleRetainsItsExistingReturnShape():
    schedule = snapSchedule(20, (0, 20, 40))

    assert set(schedule) == {'now', 'minimum', 'scheduled', 'formatted'}