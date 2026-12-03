from aios.store.store_error import StoreError


class StoreItemGone(StoreError):
    """An update for something that was not installed from the Store, or that its
    source no longer offers."""
