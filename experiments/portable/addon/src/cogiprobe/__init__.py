from importlib import import_module
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from experiments.portable.lifecycle import Lease


def activate(scope: Lease) -> None:
    scope.register(lambda event: f"package/{event}", stop)


def stop() -> None:
    pass


def dynamic() -> str:
    return import_module("mailbox").__name__
