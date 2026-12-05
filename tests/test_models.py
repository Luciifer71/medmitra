from medmitra.models import Severity


def test_severity_order():
    assert Severity.CRITICAL > Severity.MAJOR > Severity.MODERATE > Severity.MINOR
