"""Family chain helpers — one active chain per account owner."""
from rest_framework.exceptions import PermissionDenied

from .models import (
    FamilyChain,
    FamilyMember,
    Expense,
    Mile,
    Hour,
    Income,
    Deduction,
    Depreciation,
)


def get_user_chain(user):
    """Return the user's active family chain, if any."""
    if user is None or not user.is_authenticated:
        return None
    return (
        FamilyChain.objects.filter(owner_admin_user=user, status='active')
        .order_by('-created_at')
        .first()
    )


def require_user_chain(user):
    """Raise 403 if the user has not set up a family chain yet."""
    chain = get_user_chain(user)
    if chain is None:
        raise PermissionDenied('Chain not configured for this user')
    return chain


def assign_chain_to_user_records(user, chain):
    """Backfill chain id on members and transaction tables."""
    FamilyMember.objects.filter(user=user, family_chain_id__isnull=True).update(
        family_chain_id=chain.id
    )
    for model in (Expense, Mile, Hour, Income, Deduction, Depreciation):
        if any(f.name == 'family_chain_id' for f in model._meta.get_fields()):
            model.objects.filter(
                family_member__user=user,
                family_chain_id__isnull=True,
            ).update(family_chain_id=chain.id)
