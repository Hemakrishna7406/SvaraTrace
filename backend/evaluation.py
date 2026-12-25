"""Deterministic Unicode-aware lexical checks (not subjective voice quality)."""
import unicodedata


def tokens(text: str) -> list[str]:
    """NFKC + casefold, decimal digits to ASCII; keep Indic combining marks.

    Split on punctuation/symbols/whitespace. This deliberately does not
    translate or transliterate, and does not equate spoken number words.
    """
    normalized = unicodedata.normalize("NFKC", text).casefold()
    output = []
    current = []
    for char in normalized:
        category = unicodedata.category(char)
        if category.startswith(("L", "M", "N")):
            try:
                char = str(unicodedata.decimal(char))
            except ValueError:
                pass
            current.append(char)
        elif category == "Cf":
            continue  # formatting controls, e.g. script joiners
        elif current:
            output.append("".join(current))
            current = []
    if current:
        output.append("".join(current))
    return output


def word_error_rate(reference: str, transcript: str) -> float:
    """Levenshtein word edits / reference length; can exceed 1.0."""
    expected, observed = tokens(reference), tokens(transcript)
    if not expected:
        raise ValueError("Reference must contain words")
    previous = list(range(len(observed) + 1))
    for i, ref in enumerate(expected, start=1):
        row = [i] + [0] * len(observed)
        for j, hypothesis in enumerate(observed, start=1):
            row[j] = min(
                previous[j] + 1, row[j - 1] + 1,
                previous[j - 1] + (ref != hypothesis),
            )
        previous = row
    return previous[-1] / len(expected)


def entity_present(entity: str, transcript: str) -> bool:
    """Exact contiguous normalized token sequence; avoids substring matches."""
    candidate, observed = tokens(entity), tokens(transcript)
    return bool(candidate) and any(
        observed[index:index + len(candidate)] == candidate
        for index in range(len(observed) - len(candidate) + 1)
    )


def evaluate(reference: str, transcript: str, entities: tuple[str, ...]) -> tuple[float, list[dict]]:
    return word_error_rate(reference, transcript), [
        {"entity": entity, "matched": entity_present(entity, transcript)}
        for entity in entities
    ]
