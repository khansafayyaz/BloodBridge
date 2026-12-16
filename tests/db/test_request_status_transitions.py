"""State transition tests for blood request status (FR-10, DEF-06).

Valid model (FR-10, adapted to the implemented statuses):
    pending -> contacted | fulfilled | cancelled
    contacted -> fulfilled | cancelled
    fulfilled, cancelled: terminal
"""
import pytest

pytestmark = [pytest.mark.db]

VALID = [("pending", "contacted"), ("pending", "fulfilled"), ("pending", "cancelled"),
         ("contacted", "fulfilled"), ("contacted", "cancelled")]
INVALID = [("contacted", "pending"), ("fulfilled", "pending"), ("fulfilled", "contacted"),
           ("fulfilled", "cancelled"), ("cancelled", "pending"), ("cancelled", "contacted"),
           ("cancelled", "fulfilled")]


def set_status(db, request_id, status):
    db.execute("update public.blood_requests set status = %s where id = %s", (status, request_id))


@pytest.mark.parametrize("start,target", VALID, ids=[f"{a}->{b}" for a, b in VALID])
def test_valid_transitions_by_admin(db, actor, make_user, make_request, start, target):
    admin = make_user("admin")
    request_id = make_request(make_user("requester"), status=start)
    actor.user(admin)
    set_status(db, request_id, target)
    assert db.execute("select status from public.blood_requests where id = %s",
                      (request_id,)).fetchone()["status"] == target


@pytest.mark.regression
@pytest.mark.parametrize("start,target", INVALID, ids=[f"{a}->{b}" for a, b in INVALID])
@pytest.mark.xfail(strict=True, reason="DEF-06 open: transitions not enforced")
def test_def06_invalid_transitions_rejected(db, actor, make_user, make_request, expect_error, start, target):
    admin = make_user("admin")
    request_id = make_request(make_user("requester"), status=start)
    actor.user(admin)
    with expect_error("P0001", "23514", "42501"):
        set_status(db, request_id, target)
