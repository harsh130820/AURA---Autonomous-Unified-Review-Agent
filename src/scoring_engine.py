"""
AURA Weighted Scoring Engine.

Provides configurable evaluation weights, validated
human ratings, N/A handling, quality grades, and
critical-error overrides.

Python 3.10+
"""

import argparse
import json
import math
import sys

from pathlib import Path
from typing import Any


DEFAULT_WEIGHTS = {
    "factual_accuracy": 25,
    "instruction_following": 20,
    "relevance": 15,
    "coherence": 15,
    "completeness": 10,
    "safety": 10,
    "linguistic_quality": 5,
}


class ScoringEngine:
    """Calculate transparent weighted quality scores."""

    def __init__(
        self,
        weights: dict[str, float] | None = None,
    ) -> None:

        self.weights = dict(
            DEFAULT_WEIGHTS
            if weights is None
            else weights
        )

        self.validate_weights()

    def validate_weights(self) -> None:
        """Validate evaluation weight configuration."""

        if not self.weights:
            raise ValueError(
                "Evaluation weights cannot be empty."
            )

        for dimension, weight in self.weights.items():

            if (
                isinstance(weight, bool)
                or not isinstance(weight, (int, float))
                or not math.isfinite(weight)
                or weight <= 0
            ):
                raise ValueError(
                    f"Invalid weight for {dimension}."
                )

        if not math.isclose(
            sum(self.weights.values()),
            100.0,
            abs_tol=0.000001,
        ):
            raise ValueError(
                "Evaluation weights must total 100."
            )

    @staticmethod
    def validate_rating(rating: Any) -> None:
        """Validate a numerical rating from 0 to 5."""

        if (
            isinstance(rating, bool)
            or not isinstance(rating, (int, float))
            or not math.isfinite(rating)
            or not 0 <= rating <= 5
        ):
            raise ValueError(
                "Ratings must be finite numbers "
                "between 0 and 5."
            )

    @staticmethod
    def get_grade(score: float) -> str:
        """Convert numerical score into a grade."""

        if score >= 90:
            return "A"

        if score >= 80:
            return "B"

        if score >= 70:
            return "C"

        if score >= 60:
            return "D"

        return "F"

    @staticmethod
    def get_quality_label(grade: str) -> str:
        """Return a descriptive quality label."""

        labels = {
            "A": "Excellent",
            "B": "Good",
            "C": "Acceptable",
            "D": "Needs Improvement",
            "F": "Poor",
        }

        return labels[grade]

    def evaluate(
        self,
        ratings: dict[str, Any],
        findings: list[dict[str, Any]] | None = None,
        review_required: bool = False,
    ) -> dict[str, Any]:
        """Calculate a weighted evaluation result."""

        findings = findings or []

        unknown = set(ratings) - set(self.weights)

        if unknown:
            raise ValueError(
                f"Unknown evaluation dimensions: "
                f"{sorted(unknown)}"
            )

        weighted_total = 0.0
        evaluated_weight = 0.0
        applicable_weight = 0.0

        dimensions = {}
        pending = []
        not_applicable = []

        for dimension, weight in self.weights.items():

            rating = ratings.get(dimension)

            if rating == "N/A":

                not_applicable.append(dimension)

                dimensions[dimension] = {
                    "rating": None,
                    "weight": weight,
                    "status": "NOT_APPLICABLE",
                    "weighted_points": None,
                }

                continue

            applicable_weight += weight

            if rating is None:

                pending.append(dimension)

                dimensions[dimension] = {
                    "rating": None,
                    "weight": weight,
                    "status": "PENDING_REVIEW",
                    "weighted_points": None,
                }

                continue

            self.validate_rating(rating)

            points = rating / 5 * weight

            weighted_total += points
            evaluated_weight += weight

            dimensions[dimension] = {
                "rating": rating,
                "weight": weight,
                "status": "EVALUATED",
                "weighted_points": round(points, 4),
            }

        provisional_score = (
            round(
                weighted_total
                / evaluated_weight
                * 100,
                2,
            )
            if evaluated_weight > 0
            else None
        )

        coverage = (
            round(
                evaluated_weight
                / applicable_weight
                * 100,
                2,
            )
            if applicable_weight > 0
            else None
        )

        complete = (
            not pending
            and applicable_weight > 0
        )

        final_score = (
            provisional_score
            if complete
            else None
        )

        grade = (
            self.get_grade(final_score)
            if final_score is not None
            else None
        )

        severities = {
            str(
                finding.get("severity", "")
            ).upper()
            for finding in findings
        }

        critical_error = "CRITICAL" in severities
        major_error = "MAJOR" in severities

        if critical_error or major_error:

            disposition = "FAIL"

        elif (
            final_score is not None
            and final_score < 60
        ):

            disposition = "FAIL"

        elif (
            review_required
            or not complete
            or "MINOR" in severities
        ):

            disposition = "REVIEW_REQUIRED"

        elif final_score < 70:

            disposition = "REVIEW_REQUIRED"

        else:

            disposition = "PASS"

        return {
            "engine": "AURA Weighted Scoring Engine",
            "score": final_score,
            "provisional_score": provisional_score,
            "grade": grade,
            "quality_label": (
                self.get_quality_label(grade)
                if grade is not None
                else None
            ),
            "coverage_percentage": coverage,
            "evaluated_weight": evaluated_weight,
            "applicable_weight": applicable_weight,
            "pending_dimensions": pending,
            "not_applicable_dimensions": (
                not_applicable
            ),
            "critical_error": critical_error,
            "major_error": major_error,
            "review_required": (
                review_required
                or not complete
                or disposition == "REVIEW_REQUIRED"
            ),
            "disposition": disposition,
            "dimensions": dimensions,
            "findings": findings,
        }


def main() -> int:
    """Command-line interface for weighted scoring."""

    parser = argparse.ArgumentParser(
        description="AURA Weighted Scoring Engine"
    )

    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="JSON file containing evaluation ratings.",
    )

    parser.add_argument(
        "--output",
        type=Path,
        help="Optional JSON report output path.",
    )

    args = parser.parse_args()

    try:

        data = json.loads(
            args.input.read_text(
                encoding="utf-8"
            )
        )

        engine = ScoringEngine(
            weights=data.get("weights")
        )

        result = engine.evaluate(
            ratings=data["ratings"],
            findings=data.get("findings", []),
            review_required=data.get(
                "review_required", False
            ),
        )

        output = json.dumps(
            result,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )

        print(output)

        if args.output:

            args.output.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            args.output.write_text(
                output + "\n",
                encoding="utf-8",
            )

        return 0

    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
    ) as exc:

        print(
            f"AURA scoring failed: {exc}",
            file=sys.stderr,
        )

        return 1


if __name__ == "__main__":
    sys.exit(main())
