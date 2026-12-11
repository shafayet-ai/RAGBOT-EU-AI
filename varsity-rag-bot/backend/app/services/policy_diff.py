"""Policy Change Detector: structured diff between two university policy versions."""

from __future__ import annotations

import difflib


def _clean_lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def compare_policy_texts(
    *,
    left_label: str,
    left_text: str,
    right_label: str,
    right_text: str,
    left_effective_date: str | None = None,
    right_effective_date: str | None = None,
) -> dict:
    left_lines = _clean_lines(left_text)
    right_lines = _clean_lines(right_text)

    matcher = difflib.SequenceMatcher(None, left_lines, right_lines)
    added: list[str] = []
    removed: list[str] = []
    modified: list[dict[str, str]] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "insert":
            added.extend(right_lines[j1:j2])
        elif tag == "delete":
            removed.extend(left_lines[i1:i2])
        elif tag == "replace":
            old_block = left_lines[i1:i2]
            new_block = right_lines[j1:j2]
            pairs = min(len(old_block), len(new_block))
            for idx in range(pairs):
                modified.append({"before": old_block[idx], "after": new_block[idx]})
            if len(old_block) > pairs:
                removed.extend(old_block[pairs:])
            if len(new_block) > pairs:
                added.extend(new_block[pairs:])

    return {
        "left_label": left_label,
        "right_label": right_label,
        "left_effective_date": left_effective_date,
        "right_effective_date": right_effective_date,
        "similarity_ratio": round(matcher.ratio(), 3),
        "added_count": len(added),
        "removed_count": len(removed),
        "modified_count": len(modified),
        "added": added[:50],
        "removed": removed[:50],
        "modified": modified[:50],
        "note": (
            "Diff compares text versions objectively. Do not assume the newer upload is "
            "automatically the active official policy without confirming effective dates."
        ),
    }
