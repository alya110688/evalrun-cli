"""Scorers that compare an expected reply with what the stub returned."""

import re

_WHITESPACE = re.compile(r"\s+")


def exact(expected, actual):
    """True when both strings are byte-for-byte identical."""
    return expected == actual


def _squash(text):
    return _WHITESPACE.sub(" ", text.strip().lower())


def normalized(expected, actual):
    """True when the strings match after trimming, lowering and squashing spaces."""
    return _squash(expected) == _squash(actual)


SCORERS = {"exact": exact, "normalized": normalized}


def get_scorer(name):
    """Look up a scorer by name, raising KeyError for unknown names."""
    try:
        return SCORERS[name]
    except KeyError:
        raise KeyError(f"unknown scorer: {name}") from None
