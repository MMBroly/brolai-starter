from abc import ABC, abstractmethod
from importlib import import_module


class Model(ABC):
    @abstractmethod
    async def reply(self, system: str, text: str) -> str:
        """Generate a reply using the system prompt and user text."""


class EchoModel(Model):
    async def reply(self, system: str, text: str) -> str:
        return f"No real model is configured.\n{text}"


def load_model(path: str) -> Model:
    module_name, separator, class_name = path.partition(":")
    if not separator or not module_name or not class_name:
        raise ValueError("MODEL must use the module:Class format")

    adapter = getattr(import_module(module_name), class_name)
    if not isinstance(adapter, type) or not issubclass(adapter, Model):
        raise TypeError("The configured model must be a Model subclass")
    return adapter()
