"""Load prompt cases from an ini file and drive the local stub model."""

import configparser
from dataclasses import dataclass, field
from pathlib import Path


class CaseError(ValueError):
    """Raised when a case file cannot be parsed or has no usable cases."""


@dataclass(frozen=True)
class Case:
    case_id: str
    prompt: str
    expected: str
    stub_reply: str = ""
    tags: tuple = field(default_factory=tuple)


def _split_tags(raw):
    if not raw:
        return ()
    return tuple(part.strip() for part in raw.split(",") if part.strip())


def parse_cases(text, source="<string>"):
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read_string(text, source=source)
    except configparser.Error as exc:
        raise CaseError(f"cannot parse {source}: {exc}") from exc
    cases = []
    for section in parser.sections():
        if section == "meta":
            continue
        body = parser[section]
        prompt = body.get("prompt", "").strip()
        expected = body.get("expected", "").strip()
        if not prompt or not expected:
            raise CaseError(f"{source}: case {section!r} needs prompt and expected")
        cases.append(
            Case(
                case_id=section,
                prompt=prompt,
                expected=expected,
                stub_reply=body.get("stub", "").strip(),
                tags=_split_tags(body.get("tags", "")),
            )
        )
    if not cases:
        raise CaseError(f"{source}: no cases found")
    return cases


def load_cases(path):
    path = Path(path)
    if not path.is_file():
        raise CaseError(f"case file not found: {path}")
    return parse_cases(path.read_text(encoding="utf-8"), source=str(path))


class StubModel:
    """Deterministic stand-in for a model, so runs stay offline and repeatable."""

    MODES = ("echo", "upper", "empty")

    def __init__(self, mode="echo"):
        if mode not in self.MODES:
            raise CaseError(f"unknown stub mode: {mode}")
        self.mode = mode

    def respond(self, case):
        if case.stub_reply:
            return case.stub_reply
        prompt = " ".join(case.prompt.split())
        if self.mode == "upper":
            return prompt.upper()
        if self.mode == "empty":
            return ""
        return prompt
