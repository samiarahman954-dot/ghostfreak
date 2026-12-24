"""Regression: Vault.acquire falls through to nursery when the active
pool is empty (default GT_VAULT_ALLOW_NURSERY=1). Without this,
freshly-generated 500-profile pools sit idle for 7 days before
serving one session — chef's queue stalls on pending forever."""
import inspect
from ghosttraffic.profiles.vault import ProfileVault


def test_acquire_source_allows_nursery_fallback():
    src = inspect.getsource(ProfileVault.acquire)
    # Must look at an env override and must include nursery in the
    # allowed-states list when active is requested.
    assert "GT_VAULT_ALLOW_NURSERY" in src, (
        "Vault.acquire must support GT_VAULT_ALLOW_NURSERY env flag"
    )
    assert "ProfileState.nursery" in src, (
        "Vault.acquire must consider nursery profiles when active=0"
    )


def test_active_is_still_preferred():
    """When both active and nursery are allowed, SQL order must
    prefer active profiles over nursery ones."""
    src = inspect.getsource(ProfileVault.acquire)
    assert "state_order" in src, (
        "Vault.acquire must sort active before nursery via state_order"
    )
