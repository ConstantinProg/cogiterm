from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from experiments.portable.lifecycle import Lease


def activate(scope: Lease) -> None:
    scope.register(lambda event: "script/" + event, stop)


def stop() -> None:
    pass
