"""Data integrity rules enforced by the database (DEF-09, DEF-11, FR-05)."""
import pytest

pytestmark = [pytest.mark.db]


@pytest.mark.regression
def test_duplicate_open_direct_request_rejected(db, actor, make_user, make_request, expect_error):
    """DEF-09: a requester cannot hold two open direct requests to the same donor."""
    requester = make_user("requester")
    donor = make_user("donor", blood_group="O+", verified=True)
    make_request(requester, target_donor_id=donor)
    with expect_error("23505", "P0001"):
        make_request(requester, target_donor_id=donor)


def test_new_direct_request_allowed_after_previous_closed(db, actor, make_user, make_request):
    requester = make_user("requester")
    donor = make_user("donor", blood_group="O+", verified=True)
    first = make_request(requester, target_donor_id=donor)
    db.execute("update public.blood_requests set status = 'cancelled' where id = %s", (first,))
    make_request(requester, target_donor_id=donor)


def test_general_requests_are_not_deduplicated(db, make_user, make_request):
    requester = make_user("requester")
    make_request(requester)
    make_request(requester)


@pytest.mark.regression
@pytest.mark.parametrize("age,accepted", [(17, False), (18, True), (40, True), (65, True), (66, False)])
def test_donor_age_boundaries(db, make_user, expect_error, age, accepted):
    """DEF-11 / BVA: donor age accepted from 18 to 65 inclusive (platform rule already shown in the signup form)."""
    if accepted:
        make_user("donor", blood_group="A+", age=age)
    else:
        with expect_error("23514"):
            make_user("donor", blood_group="A+", age=age)


@pytest.mark.parametrize("units,accepted", [(0, False), (1, True), (10, True), (11, False)])
def test_request_units_boundaries(db, make_user, make_request, expect_error, units, accepted):
    """FR-05 / BVA: units must be between 1 and 10."""
    requester = make_user("requester")
    if accepted:
        make_request(requester, units=units)
    else:
        with expect_error("23514"):
            make_request(requester, units=units)


@pytest.mark.parametrize("group,accepted", [("A+", True), ("O-", True), ("AB-", True), ("C+", False), ("", False),
                                            ("o+", False)])
def test_blood_group_equivalence_classes(db, make_user, make_request, expect_error, group, accepted):
    """FR-04 / EP: only the eight ABO/Rh groups are valid."""
    requester = make_user("requester")
    if accepted:
        make_request(requester, blood_group=group)
    else:
        with expect_error("23514"):
            make_request(requester, blood_group=group)
