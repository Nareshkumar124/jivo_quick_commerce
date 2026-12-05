"""Product cost (ADR 0005, 08 §10): the cost history, lookups at a time, setting a cost and the CSV
import. Test case ids P8-TC-PL-nn (feature brief docs/plan/feature-profit-loss.md)."""

from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from apps.accounts import roles
from apps.accounts.tests.factories import StaffUserFactory
from apps.catalog import costs
from apps.catalog.models import CostSource, VariantCost
from apps.catalog.tests.factories import VariantFactory
from apps.core.models import AuditLog

pytestmark = pytest.mark.django_db
IST = ZoneInfo("Asia/Kolkata")
D = Decimal


def at(day: int, hour: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, tzinfo=IST)


def add_cost(variant, amount, when, **kwargs):
    return VariantCost.objects.create(
        variant=variant, unit_cost=D(amount), effective_from=when, **kwargs
    )


def role_user(role):
    user = StaffUserFactory()
    user.groups.add(Group.objects.get(name=role))
    return user


@pytest.fixture
def owner():
    return role_user(roles.SUPER_ADMIN)


class TestHistoryAndLookup:
    def test_cost_at_follows_the_history(self):
        """P8-TC-PL-01: the cost at a time is the latest row at or before it; none before the
        first row."""
        variant = VariantFactory()
        add_cost(variant, "80.00", at(1))
        add_cost(variant, "90.00", at(10))
        assert costs.cost_at(variant.pk, at(1) - timedelta(seconds=1)) is None
        assert costs.cost_at(variant.pk, at(1)) == D("80.00")
        assert costs.cost_at(variant.pk, at(9, 23)) == D("80.00")
        assert costs.cost_at(variant.pk, at(10)) == D("90.00")
        assert costs.cost_at(variant.pk, at(20)) == D("90.00")

    def test_same_start_newest_row_wins(self):
        """P8-TC-PL-01: a correction with the same start replaces the earlier row going forward."""
        variant = VariantFactory()
        add_cost(variant, "80.00", at(1))
        add_cost(variant, "85.00", at(1))
        assert costs.cost_at(variant.pk, at(2)) == D("85.00")
        assert costs.costs_at([variant.pk], at(2)) == {variant.pk: D("85.00")}
        assert costs.CostBook([variant.pk]).at(variant.pk, at(2)) == D("85.00")

    def test_bulk_lookup_and_book_agree(self):
        one, two, none = VariantFactory(), VariantFactory(), VariantFactory()
        add_cost(one, "10.00", at(1))
        add_cost(one, "12.00", at(5))
        add_cost(two, "20.00", at(3))
        found = costs.costs_at([one.pk, two.pk, none.pk, one.pk], at(4))
        assert found == {one.pk: D("10.00"), two.pk: D("20.00")}
        assert costs.costs_at([], at(4)) == {}
        book = costs.CostBook([one.pk, two.pk, none.pk])
        assert book.at(one.pk, at(4)) == D("10.00")
        assert book.at(one.pk, at(6)) == D("12.00")
        assert book.at(two.pk, at(2)) is None
        assert book.at(none.pk, at(6)) is None
        assert book.at(one.pk, None) is None
        assert costs.CostBook([]).at(one.pk, at(6)) is None

    def test_history_is_append_only(self):
        variant = VariantFactory()
        row = add_cost(variant, "10.00", at(1))
        row.unit_cost = D("11.00")
        with pytest.raises(ValidationError):
            row.save()
        with pytest.raises(ValidationError):
            row.delete()
        with pytest.raises(ValidationError):
            VariantCost.objects.filter(pk=row.pk).update(unit_cost=D("1.00"))
        with pytest.raises(ValidationError):
            VariantCost.objects.filter(pk=row.pk).delete()
        assert str(VariantCost.objects.get(pk=row.pk)).startswith(f"{variant.pk}: 10.00 from")

    def test_snapshot_sets_cost_or_none(self):
        costed, missing = VariantFactory(), VariantFactory()
        add_cost(costed, "50.00", at(1))

        class Line:
            def __init__(self, variant_id):
                self.variant_id, self.unit_cost = variant_id, "unset"

        lines = [Line(costed.pk), Line(missing.pk)]
        costs.snapshot_unit_costs(lines, at(2))
        assert [line.unit_cost for line in lines] == [D("50.00"), None]


class TestSetCost:
    def test_owner_sets_a_cost_with_history_and_audit(self, owner):
        """P8-TC-PL-02: a new row each time; the old one stays as history."""
        variant = VariantFactory(selling_price=D("200.00"), mrp=D("200.00"))
        first = costs.set_variant_cost(owner, variant.pk, "120.5", effective_from=date(2026, 12, 1))
        assert first.unit_cost == D("120.50")
        assert first.effective_from == at(1)
        assert first.source == CostSource.MANUAL
        assert first.created_by == owner
        second = costs.set_variant_cost(owner, variant.pk, D("125.00"), note=" new rate ")
        assert second.note == "new rate"
        assert timezone.now() - second.effective_from < timedelta(minutes=1)
        history = list(costs.cost_history(owner, variant.pk))
        assert [row.pk for row in history] == [second.pk, first.pk]
        assert costs.current_costs(owner)[variant.pk] == D("125.00")
        assert AuditLog.objects.filter(action="catalog.cost_set").count() == 2

    def test_accepts_an_aware_datetime(self, owner):
        variant = VariantFactory()
        row = costs.set_variant_cost(owner, variant.pk, "10", effective_from=at(3, 9))
        assert row.effective_from == at(3, 9)

    @pytest.mark.parametrize(
        ("value", "field"),
        [
            ("0", "unit_cost"),
            ("-5", "unit_cost"),
            ("abc", "unit_cost"),
            ("NaN", "unit_cost"),
            ("10.555", "unit_cost"),
            ("2000000", "unit_cost"),
            ("".join(map(chr, (0x661, 0x662, 0x660))), "unit_cost"),  # Arabic-Indic 120
            ("".join(map(chr, (0xFF11, 0xFF12, 0xFF10))), "unit_cost"),  # fullwidth 120
            ("1e2", "unit_cost"),
            ("1E+2", "unit_cost"),
            ("+5", "unit_cost"),
            ("5.", "unit_cost"),
            (".5", "unit_cost"),
            ("Infinity", "unit_cost"),
        ],
    )
    def test_bad_cost(self, owner, value, field):
        variant = VariantFactory()
        with pytest.raises(ValidationError) as caught:
            costs.set_variant_cost(owner, variant.pk, value)
        assert field in caught.value.message_dict
        assert not VariantCost.objects.exists()

    def test_plain_amounts_are_accepted(self, owner):
        """Review fix: ASCII digits, optional thousands commas, up to 2 decimals."""
        variant = VariantFactory()
        assert costs.parse_unit_cost(" 1,200.5 ") == D("1200.50")
        assert costs.parse_unit_cost(D("125.00")) == D("125.00")
        assert costs.parse_unit_cost(7) == D("7.00")
        with pytest.raises(ValidationError, match="2 decimals"):
            costs.parse_unit_cost("10.555")
        assert costs.set_variant_cost(owner, variant.pk, "99").unit_cost == D("99.00")

    @pytest.mark.parametrize("value", ["20261201", "2026-12-1", "2026-W49-1", "2026-12-01T00:00"])
    def test_only_yyyy_mm_dd_dates(self, value):
        """Review fix: compact and other ISO forms are refused."""
        with pytest.raises(ValidationError, match="YYYY-MM-DD"):
            costs.parse_effective_from(value)

    def test_bad_date_note_and_variant(self, owner):
        variant = VariantFactory()
        with pytest.raises(ValidationError) as caught:
            costs.set_variant_cost(owner, variant.pk, "10", effective_from="01-12-2026")
        assert "effective_from" in caught.value.message_dict
        with pytest.raises(ValidationError) as caught:
            costs.set_variant_cost(owner, variant.pk, "10", effective_from=datetime(2026, 12, 1))
        assert "effective_from" in caught.value.message_dict
        with pytest.raises(ValidationError) as caught:
            costs.set_variant_cost(owner, variant.pk, "10", note="x" * 201)
        assert "note" in caught.value.message_dict
        with pytest.raises(ValidationError) as caught:
            costs.set_variant_cost(owner, 0, "10")
        assert "variant" in caught.value.message_dict

    def test_superuser_may_set(self, superuser):
        variant = VariantFactory()
        assert costs.set_variant_cost(superuser, variant.pk, "5").unit_cost == D("5.00")

    @pytest.mark.parametrize(
        "role",
        [
            roles.OPS,
            roles.STORE_MANAGER,
            roles.STORE_STAFF,
            roles.CATALOG_MANAGER,
            roles.SUPPORT,
            roles.FINANCE,
        ],
    )
    def test_other_roles_can_neither_see_nor_set(self, role):
        """P8-TC-PL-03: owners only (ADR 0005 §6)."""
        user = role_user(role)
        variant = VariantFactory()
        assert not costs.can_view_costs(user)
        assert not costs.can_manage_costs(user)
        with pytest.raises(PermissionDenied):
            costs.set_variant_cost(user, variant.pk, "10")
        with pytest.raises(PermissionDenied):
            costs.cost_history(user)
        with pytest.raises(PermissionDenied):
            costs.current_costs(user)
        with pytest.raises(PermissionDenied):
            costs.import_costs_csv(user, "sku,unit_cost\n")

    def test_customers_and_anonymous_are_refused(self, user):
        from django.contrib.auth.models import AnonymousUser

        assert not costs.can_view_costs(user)
        assert not costs.can_view_costs(AnonymousUser())
        assert not costs.can_view_costs(None)


class TestCsvImport:
    def test_valid_file_saves_every_row(self, owner):
        """P8-TC-PL-04: sku or SAP code, cost, optional IST start date; all saved, audited."""
        oil = VariantFactory(sku="OIL-1L", selling_price=D("279.00"), mrp=D("349.00"))
        water = VariantFactory(sku="WATER-1L", sap_item_code="SAP-77")
        content = (
            "﻿SKU,Unit_Cost,Effective_From\n"
            "OIL-1L,180.00,2026-12-01\n"
            "SAP-77,60,\n"
            "OIL-1L,185.25,2026-12-10\n"
            ",,\n"
        ).encode()
        result = costs.import_costs_csv(owner, content)
        assert result.ok
        assert result.saved == 3
        assert result.error_count == 0
        assert [row.line for row in result.rows] == [1, 2, 3]
        assert costs.cost_at(oil.pk, at(5)) == D("180.00")
        assert costs.cost_at(oil.pk, at(11)) == D("185.25")
        assert costs.cost_at(water.pk, timezone.now()) == D("60.00")
        assert set(VariantCost.objects.values_list("source", flat=True)) == {CostSource.CSV}
        assert AuditLog.objects.filter(action="catalog.cost_import").count() == 1

    def test_dry_run_saves_nothing_and_warns(self, owner):
        VariantFactory(sku="OIL-1L", selling_price=D("100.00"), mrp=D("100.00"))
        result = costs.import_costs_csv(owner, "sku,unit_cost\nOIL-1L,100.00\n", dry_run=True)
        assert result.ok
        assert result.dry_run
        assert result.saved == 0
        assert "not below the selling price" in result.rows[0].warning
        assert not VariantCost.objects.exists()

    def test_any_bad_row_saves_nothing_and_reports_each_row(self, owner):
        """P8-TC-PL-05: row-level validation report; all or nothing."""
        VariantFactory(sku="OIL-1L")
        content = (
            "sku,unit_cost,effective_from\n"
            "OIL-1L,180,2026-12-01\n"
            "NOPE,10,\n"
            "OIL-1L,abc,\n"
            "OIL-1L,10,2026/12/01\n"
            "OIL-1L,190,2026-12-01\n"
            ",5,\n"
        )
        result = costs.import_costs_csv(owner, content)
        assert not result.ok
        assert result.saved == 0
        assert result.error_count == 5
        errors = {row.line: row.error for row in result.rows}
        assert errors[1] == ""
        assert "Unknown SKU" in errors[2]
        assert "number" in errors[3]
        assert "YYYY-MM-DD" in errors[4]
        assert "line 1" in errors[5]
        assert "empty" in errors[6]
        assert not VariantCost.objects.exists()

    @pytest.mark.parametrize(
        ("content", "message"),
        [
            ("", "first row"),
            ("name,price\nx,1\n", "first row"),
            ("sku,unit_cost\n", "no rows"),
            (b"\xff\xfe\x00bad", "UTF-8"),
        ],
    )
    def test_file_level_errors(self, owner, content, message):
        result = costs.import_costs_csv(owner, content)
        assert not result.ok
        assert message in result.error

    def test_unreadable_csv_is_a_file_error(self, owner):
        """Review fix: a field over the csv module's size limit is a file-level error (no 500)."""
        content = "sku,unit_cost\n" + "A" * 200_000 + ",1\n"
        result = costs.import_costs_csv(owner, content)
        assert not result.ok
        assert "could not be read as CSV" in result.error
        assert not VariantCost.objects.exists()

    def test_too_many_rows(self, owner, monkeypatch):
        monkeypatch.setattr(costs, "MAX_IMPORT_ROWS", 2)
        result = costs.import_costs_csv(owner, "sku,unit_cost\na,1\nb,1\nc,1\n")
        assert "At most 2" in result.error
