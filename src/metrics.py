
"""
AURA Quality Metrics Engine.

Provides reusable mathematical metrics for AI evaluation,
OCR, audio transcription, text classification, named entity
recognition, image annotation, RLHF preference evaluation,
and inter-annotator agreement.

All metrics use the Python standard library.
"""

import math
import unicodedata

from collections import Counter
from typing import Any, Hashable, Sequence


def normalize_text(
    text: str,
    normalization: str = "NFC",
    case_sensitive: bool = True,
    collapse_whitespace: bool = False,
) -> str:
    """Normalize multilingual text without changing its meaning."""

    if not isinstance(text, str):
        raise TypeError("Text must be a string.")

    if normalization not in {
        "NFC", "NFD", "NFKC", "NFKD", "none"
    }:
        raise ValueError(
            f"Unsupported normalization: {normalization}"
        )

    if normalization != "none":
        text = unicodedata.normalize(
            normalization, text
        )

    if not case_sensitive:
        text = text.casefold()

    if collapse_whitespace:
        text = " ".join(text.split())

    return text


def safe_divide(
    numerator: float,
    denominator: float,
    default: float = 0.0,
) -> float:
    """Perform division with explicit zero handling."""

    if denominator == 0:
        return default

    return numerator / denominator


def levenshtein_distance(
    reference: Sequence[Any],
    prediction: Sequence[Any],
) -> int:
    """Calculate insertion, deletion and substitution distance."""

    if len(reference) < len(prediction):
        reference, prediction = prediction, reference

    previous = list(
        range(len(prediction) + 1)
    )

    for i, ref_item in enumerate(reference, start=1):

        current = [i]

        for j, pred_item in enumerate(
            prediction, start=1
        ):

            insertion = current[j - 1] + 1
            deletion = previous[j] + 1

            substitution = (
                previous[j - 1]
                + int(ref_item != pred_item)
            )

            current.append(
                min(
                    insertion,
                    deletion,
                    substitution,
                )
            )

        previous = current

    return previous[-1]


def exact_match(
    reference: Any,
    prediction: Any,
) -> bool:
    """Check whether reference and prediction are identical."""

    return reference == prediction


def text_exact_match(
    reference: str,
    prediction: str,
    normalization: str = "NFC",
    case_sensitive: bool = True,
) -> bool:
    """Compare normalized text values."""

    reference = normalize_text(
        reference,
        normalization,
        case_sensitive,
    )

    prediction = normalize_text(
        prediction,
        normalization,
        case_sensitive,
    )

    return reference == prediction


def character_error_rate(
    reference: str,
    prediction: str,
    normalization: str = "NFC",
    case_sensitive: bool = True,
) -> float | None:
    """Calculate character-level error rate."""

    reference = normalize_text(
        reference,
        normalization,
        case_sensitive,
    )

    prediction = normalize_text(
        prediction,
        normalization,
        case_sensitive,
    )

    if not reference:
        return 0.0 if not prediction else None

    distance = levenshtein_distance(
        reference,
        prediction,
    )

    return distance / len(reference)


def word_error_rate(
    reference: str,
    prediction: str,
    normalization: str = "NFC",
    case_sensitive: bool = True,
) -> float | None:
    """Calculate word-level error rate using whitespace tokens."""

    reference_words = normalize_text(
        reference,
        normalization,
        case_sensitive,
    ).split()

    prediction_words = normalize_text(
        prediction,
        normalization,
        case_sensitive,
    ).split()

    if not reference_words:
        return 0.0 if not prediction_words else None

    distance = levenshtein_distance(
        reference_words,
        prediction_words,
    )

    return distance / len(reference_words)


def precision_recall_f1(
    true_positives: int,
    false_positives: int,
    false_negatives: int,
) -> dict[str, float]:
    """Calculate precision, recall and F1 score."""

    counts = (
        true_positives,
        false_positives,
        false_negatives,
    )

    if any(
        type(value) is not int or value < 0
        for value in counts
    ):
        raise ValueError(
            "Confusion counts must be non-negative integers."
        )

    precision = safe_divide(
        true_positives,
        true_positives + false_positives,
    )

    recall = safe_divide(
        true_positives,
        true_positives + false_negatives,
    )

    f1 = safe_divide(
        2 * precision * recall,
        precision + recall,
    )

    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def entity_metrics(
    reference: Sequence[Hashable],
    prediction: Sequence[Hashable],
) -> dict[str, Any]:
    """Calculate exact-match entity evaluation metrics."""

    reference_counts = Counter(reference)
    prediction_counts = Counter(prediction)

    true_positives = sum(
        (
            reference_counts
            & prediction_counts
        ).values()
    )

    false_positives = (
        sum(prediction_counts.values())
        - true_positives
    )

    false_negatives = (
        sum(reference_counts.values())
        - true_positives
    )

    metrics = precision_recall_f1(
        true_positives,
        false_positives,
        false_negatives,
    )

    return {
        "true_positives": true_positives,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        **metrics,
    }


def ner_metrics(
    reference: Sequence[dict[str, Any]],
    prediction: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    """Evaluate NER using exact start, end and label matching."""

    def convert_entities(
        entities: Sequence[dict[str, Any]],
    ) -> list[tuple[int, int, str]]:

        converted = []

        for entity in entities:

            start = entity["start"]
            end = entity["end"]
            label = entity["label"]

            if (
                type(start) is not int
                or type(end) is not int
                or start < 0
                or end <= start
            ):
                raise ValueError(
                    "Invalid entity offsets."
                )

            if not isinstance(label, str) or not label:
                raise ValueError(
                    "Invalid entity label."
                )

            converted.append(
                (start, end, label)
            )

        return converted

    return entity_metrics(
        convert_entities(reference),
        convert_entities(prediction),
    )


def validate_bbox(
    box: Sequence[float],
) -> tuple[float, float, float, float]:
    """Validate an XYXY bounding box."""

    if len(box) != 4:
        raise ValueError(
            "Bounding box must contain four coordinates."
        )

    if any(
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        for value in box
    ):
        raise ValueError(
            "Bounding box coordinates must be numeric."
        )

    x1, y1, x2, y2 = map(float, box)

    if not all(
        math.isfinite(value)
        for value in (x1, y1, x2, y2)
    ):
        raise ValueError(
            "Coordinates must be finite."
        )

    if x2 <= x1 or y2 <= y1:
        raise ValueError(
            "Bounding box must have positive area."
        )

    return x1, y1, x2, y2


def bounding_box_iou(
    reference: Sequence[float],
    prediction: Sequence[float],
) -> float:
    """Calculate intersection over union for XYXY boxes."""

    ax1, ay1, ax2, ay2 = validate_bbox(reference)
    bx1, by1, bx2, by2 = validate_bbox(prediction)

    intersection_width = max(
        0.0,
        min(ax2, bx2) - max(ax1, bx1),
    )

    intersection_height = max(
        0.0,
        min(ay2, by2) - max(ay1, by1),
    )

    intersection = (
        intersection_width
        * intersection_height
    )

    reference_area = (
        (ax2 - ax1) * (ay2 - ay1)
    )

    prediction_area = (
        (bx2 - bx1) * (by2 - by1)
    )

    union = (
        reference_area
        + prediction_area
        - intersection
    )

    return safe_divide(
        intersection,
        union,
    )


def mask_iou(
    reference: Sequence[Sequence[int]],
    prediction: Sequence[Sequence[int]],
) -> float | None:
    """Calculate IoU for two-dimensional binary masks."""

    if not reference or not prediction:
        raise ValueError(
            "Masks must not be empty."
        )

    if len(reference) != len(prediction):
        raise ValueError(
            "Masks must have identical dimensions."
        )

    width = len(reference[0])

    if width == 0:
        raise ValueError(
            "Mask width must be positive."
        )

    intersection = 0
    union = 0

    for ref_row, pred_row in zip(
        reference, prediction
    ):

        if (
            len(ref_row) != width
            or len(pred_row) != width
        ):
            raise ValueError(
                "Masks must be rectangular and equal-sized."
            )

        for ref_pixel, pred_pixel in zip(
            ref_row, pred_row
        ):

            if (
                ref_pixel not in (0, 1)
                or pred_pixel not in (0, 1)
            ):
                raise ValueError(
                    "Masks must contain binary values."
                )

            intersection += int(
                bool(ref_pixel) and bool(pred_pixel)
            )

            union += int(
                bool(ref_pixel) or bool(pred_pixel)
            )

    if union == 0:
        return None

    return intersection / union


def classification_accuracy(
    reference: Sequence[Any],
    prediction: Sequence[Any],
) -> float:
    """Calculate classification accuracy."""

    if len(reference) != len(prediction):
        raise ValueError(
            "Reference and prediction lengths must match."
        )

    if not reference:
        raise ValueError(
            "Evaluation requires at least one record."
        )

    correct = sum(
        ref == pred
        for ref, pred in zip(
            reference, prediction
        )
    )

    return correct / len(reference)


def percentage_agreement(
    annotator_a: Sequence[Any],
    annotator_b: Sequence[Any],
) -> float:
    """Calculate observed agreement as a ratio from zero to one."""

    return classification_accuracy(
        annotator_a,
        annotator_b,
    )


def cohens_kappa(
    annotator_a: Sequence[Hashable],
    annotator_b: Sequence[Hashable],
) -> float | None:
    """Calculate chance-adjusted agreement between two annotators."""

    observed = percentage_agreement(
        annotator_a,
        annotator_b,
    )

    total = len(annotator_a)

    counts_a = Counter(annotator_a)
    counts_b = Counter(annotator_b)

    labels = set(counts_a) | set(counts_b)

    expected = sum(
        (
            counts_a[label] / total
        ) * (
            counts_b[label] / total
        )
        for label in labels
    )

    if expected == 1.0:
        return None

    return (
        observed - expected
    ) / (
        1.0 - expected
    )


def preference_match(
    reference: str,
    prediction: str,
) -> bool:
    """Compare expected and selected RLHF preferences."""

    return exact_match(
        reference,
        prediction,
    )


def missing_required_fields(
    record: dict[str, Any],
    required_fields: Sequence[str],
) -> list[str]:
    """Identify required fields that are absent."""

    return sorted(
        set(required_fields) - set(record)
    )


def text_quality_metrics(
    reference: str,
    prediction: str,
    normalization: str = "NFC",
    case_sensitive: bool = True,
) -> dict[str, Any]:
    """Generate combined reference-based text quality metrics."""

    normalized_reference = normalize_text(
        reference,
        normalization,
        case_sensitive,
    )

    normalized_prediction = normalize_text(
        prediction,
        normalization,
        case_sensitive,
    )

    return {
        "exact_match": text_exact_match(
            reference,
            prediction,
            normalization,
            case_sensitive,
        ),
        "cer": character_error_rate(
            reference,
            prediction,
            normalization,
            case_sensitive,
        ),
        "wer": word_error_rate(
            reference,
            prediction,
            normalization,
            case_sensitive,
        ),
        "edit_distance": levenshtein_distance(
            normalized_reference,
            normalized_prediction,
        ),
    }


__all__ = [
    "normalize_text",
    "safe_divide",
    "levenshtein_distance",
    "exact_match",
    "text_exact_match",
    "character_error_rate",
    "word_error_rate",
    "precision_recall_f1",
    "entity_metrics",
    "ner_metrics",
    "validate_bbox",
    "bounding_box_iou",
    "mask_iou",
    "classification_accuracy",
    "percentage_agreement",
    "cohens_kappa",
    "preference_match",
    "missing_required_fields",
    "text_quality_metrics",
]
