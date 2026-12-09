"""A local demonstration of review, consent, and placeholder restoration."""

import re
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
import sys

EXAMPLES = Path(__file__).resolve().parent / "examples"
DESTINATION = "Local translation simulator"
INSTRUCTION = (
    "Translate English to Japanese. Preserve every placeholder exactly once "
    "and keep paragraph breaks."
)
PLACEHOLDER_PREFIX = "⟦P"
PLACEHOLDER = re.compile(r"⟦P[0-9]+⟧")
SAMPLE_VALUES = ("REF-7824", "$840.00")


@dataclass(frozen=True)
class PreparedTranslation:
    payload: bytes
    replacements: dict[str, str]


def protected_ranges(source, values):
    """Find all literal occurrences and merge overlapping ranges."""
    ranges = []
    for value in values:
        if not value or value not in source:
            raise ValueError("Each protected value must be nonempty and present.")
        start = source.find(value)
        while start != -1:
            ranges.append((start, start + len(value)))
            start = source.find(value, start + 1)

    merged = []
    for start, end in sorted(ranges):
        if merged and start < merged[-1][1]:
            previous_start, previous_end = merged[-1]
            merged[-1] = (previous_start, max(previous_end, end))
        else:
            merged.append((start, end))
    return merged


def prepare_translation(source, values):
    if PLACEHOLDER_PREFIX in source:
        raise ValueError("The source contains a reserved placeholder prefix.")
    values = tuple(values)
    pieces = []
    replacements = {}
    cursor = 0
    for index, (start, end) in enumerate(protected_ranges(source, values), start=1):
        placeholder = f"⟦P{index:03d}⟧"
        pieces.extend((source[cursor:start], placeholder))
        replacements[placeholder] = source[start:end]
        cursor = end
    pieces.append(source[cursor:])

    fields = {
        "destination": DESTINATION,
        "system": INSTRUCTION,
        "text": "".join(pieces),
    }
    if any(value in field for value in values for field in fields.values()):
        raise ValueError("A protected value is still present in the request.")
    payload = json.dumps(fields, ensure_ascii=False, indent=2).encode("utf-8")
    return PreparedTranslation(payload, replacements)


def restore_translation(reply, replacements):
    if (
        Counter(PLACEHOLDER.findall(reply)) != Counter(replacements.keys())
        or PLACEHOLDER_PREFIX in PLACEHOLDER.sub("", reply)
    ):
        raise ValueError("The simulator reply did not preserve the expected placeholders.")
    return PLACEHOLDER.sub(lambda match: replacements[match[0]], reply)


class LocalSimulator:
    """Record the approved bytes and replay a hand-written sample translation."""

    def __init__(self, reply):
        self.reply = reply
        self.requests = []

    def send(self, payload):
        self.requests.append(payload)
        return self.reply


def run_workflow(source, values, simulator, answers, output):
    prepared = prepare_translation(source, values)
    output.write(f"Original (local only)\n{source}\n\n")
    output.write("Request preview (the entire JSON passed to the simulator)\n")
    output.write(prepared.payload.decode("utf-8"))
    output.write("\n\nType send to approve, or press Enter to cancel.\n")
    output.flush()

    if answers.readline().rstrip("\r\n") != "send":
        output.write("Canceled. Simulator calls: 0.\n")
        return 0

    reply = simulator.send(prepared.payload)
    try:
        translated = restore_translation(reply, prepared.replacements)
    except ValueError as error:
        output.write(f"Translation withheld. {error}\n")
        return 1
    output.write(f"Translation (restored locally)\n{translated}\n")
    return 0


def main():
    source = (EXAMPLES / "source.txt").read_text(encoding="utf-8").removesuffix("\n")
    reply = (EXAMPLES / "mock-response.txt").read_text(encoding="utf-8").removesuffix("\n")
    return run_workflow(source, SAMPLE_VALUES, LocalSimulator(reply), sys.stdin, sys.stdout)


if __name__ == "__main__":
    sys.exit(main())
