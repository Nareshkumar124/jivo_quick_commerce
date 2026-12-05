"""ADR 0005 §6 (user decision 2026-12-05): cost prices and profit are for owners only. The
`reports.view_profit` and `catalog.*_variantcost` permissions belong to Super Admin (and
superusers) and to no other role; no API contract exposes a cost or gateway fee field.
Test case P8-TC-PL-19."""

import re
from pathlib import Path

import pytest
from django.conf import settings
from django.contrib.auth.models import Group

from apps.accounts import roles
from apps.accounts.tests.factories import StaffUserFactory, SuperUserFactory

pytestmark = pytest.mark.django_db
PERMISSIONS = set(roles.COST_PERMISSIONS)
# Field and component names that must never appear in the API contract.
HIDDEN_NAMES = ("unit_cost", "gateway_fee", "gateway_fee_tax", "VariantCost")


def granted(group: Group) -> set[str]:
    return {
        f"{app}.{codename}"
        for app, codename in group.permissions.values_list("content_type__app_label", "codename")
    }


def test_no_role_list_names_them():
    for role, perms in roles.ROLE_PERMISSIONS.items():
        assert not set(perms) & PERMISSIONS, role


def test_only_super_admin_gets_them():
    roles.sync_roles()
    for group in Group.objects.filter(name__in=[*roles.ROLE_PERMISSIONS]):
        has = granted(group) & PERMISSIONS
        assert has == (PERMISSIONS if group.name == roles.SUPER_ADMIN else set()), group.name


@pytest.mark.parametrize("role", sorted(set(roles.ROLE_PERMISSIONS) - {roles.SUPER_ADMIN}))
def test_staff_of_other_roles_lack_them(role):
    user = StaffUserFactory()
    user.groups.add(Group.objects.get(name=role))
    assert not any(user.has_perm(perm) for perm in PERMISSIONS)


def test_super_admin_and_superuser_have_them():
    owner = StaffUserFactory()
    owner.groups.add(Group.objects.get(name=roles.SUPER_ADMIN))
    assert all(owner.has_perm(perm) for perm in PERMISSIONS)
    assert all(SuperUserFactory().has_perm(perm) for perm in PERMISSIONS)


def test_api_contract_has_no_cost_or_fee_field():
    schema = (Path(settings.BASE_DIR) / "openapi" / "schema.yaml").read_text(encoding="utf-8")
    for name in HIDDEN_NAMES:
        assert not re.search(r"\b" + re.escape(name) + r"\b", schema), name
