from typing import Any

import yaml


class _LiteralDumper(yaml.SafeDumper):
    """Writes text with line breaks as a `|` block, so a prompt reads as written."""


def _string(dumper: yaml.SafeDumper, value: str) -> yaml.ScalarNode:
    style = "|" if "\n" in value else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


_LiteralDumper.add_representer(str, _string)


class DocumentYaml:
    """A document as readable YAML, for a human to approve."""

    @staticmethod
    def dump(document: Any) -> str:
        return yaml.dump(
            document,
            Dumper=_LiteralDumper,
            allow_unicode=True,
            sort_keys=False,
            default_flow_style=False,
            width=100,
        ).rstrip()
