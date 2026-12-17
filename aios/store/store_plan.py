from typing import Any

from pydantic import BaseModel

from aios.store.store_item import StoreItem
from aios.store.store_ref import StoreRef
from aios.variables.variable_field import VariableField


class StorePlan(BaseModel):
    """What installing an item would do: what it brings, what is there already,
    what neither the source nor the installation has, and what it asks for."""

    item: StoreItem
    install: list[StoreItem]
    """Requirements first, the item last, so whatever it uses exists before it."""
    kept: list[StoreRef] = []
    missing: list[StoreRef] = []
    variables: list[VariableField] = []
    merged: dict[str, Any] | None = None
    """For an update of an agent or skill changed here: the item's new version with
    those changes kept (`StoreMerge`), installed instead of the source's document."""
    conflicts: list[str] = []
    """The fields both the source and this installation changed differently: the
    update then needs `overwrite`, which takes the source's version as it is."""

    @property
    def code(self) -> bool:
        return any(i.code_folder is not None for i in self.install)

    @property
    def runs_program(self) -> bool:
        """Whether it brings a program that runs on this server (`StoreItem.runs_program`),
        which needs the administrator's trust in the source."""
        return any(i.runs_program for i in self.install)
