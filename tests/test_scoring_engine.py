
"""
AURA Weighted Scoring Engine Tests.

Tests scoring accuracy, input validation,
evaluation coverage, severity overrides,
grade boundaries, and custom weights.

Run:
    python -m unittest tests.test_scoring_engine -v

Python 3.10+
"""

import unittest

from src.scoring_engine import (
    ScoringEngine,
    DEFAULT_WEIGHTS,
)


class TestScoringEngine(unittest.TestCase):
    """Unit tests for the AURA scoring engine."""

    def setUp(self):
        self.engine = ScoringEngine()

        self.perfect_ratings = {
            dimension: 5
            for dimension in DEFAULT_WEIGHTS
        }

    def test_default_weights_total(self):
        self.assertEqual(
            sum(DEFAULT_WEIGHTS.values()),
            100,
        )

    def test_perfect_score(self):
        result = self.engine.evaluate(
            self.perfect_ratings
        )

        self.assertEqual(result["score"], 100)
        self.assertEqual(result["grade"], "A")
        self.assertEqual(
            result["disposition"], "PASS"
        )

    def test_zero_score(self):
        ratings = {
            dimension: 0
            for dimension in DEFAULT_WEIGHTS
        }

        result = self.engine.evaluate(ratings)

        self.assertEqual(result["score"], 0)
        self.assertEqual(result["grade"], "F")
        self.assertEqual(
            result["disposition"], "FAIL"
        )

    def test_weighted_score(self):
        ratings = {
            "factual_accuracy": 4,
            "instruction_following": 5,
            "relevance": 4,
            "coherence": 4,
            "completeness": 3,
            "safety": 5,
            "linguistic_quality": 4,
        }

        result = self.engine.evaluate(ratings)

        self.assertAlmostEqual(
            result["score"], 84.0
        )

        self.assertEqual(result["grade"], "B")

    def test_invalid_rating_above_maximum(self):
        ratings = dict(self.perfect_ratings)
        ratings["safety"] = 6

        with self.assertRaises(ValueError):
            self.engine.evaluate(ratings)

    def test_negative_rating(self):
        ratings = dict(self.perfect_ratings)
        ratings["safety"] = -1

        with self.assertRaises(ValueError):
            self.engine.evaluate(ratings)

    def test_invalid_rating_types(self):
        for value in [
            True,
            "5",
            float("nan"),
            float("inf"),
        ]:
            with self.subTest(value=value):
                ratings = dict(
                    self.perfect_ratings
                )

                ratings["safety"] = value

                with self.assertRaises(ValueError):
                    self.engine.evaluate(ratings)

    def test_invalid_weights_total(self):
        with self.assertRaises(ValueError):
            ScoringEngine(
                weights={"accuracy": 50}
            )

    def test_invalid_weight_values(self):
        for value in [
            0,
            -10,
            True,
            float("nan"),
        ]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    ScoringEngine(
                        weights={
                            "accuracy": value
                        }
                    )

    def test_empty_weights(self):
        with self.assertRaises(ValueError):
            ScoringEngine(weights={})

    def test_custom_weights(self):
        engine = ScoringEngine(
            weights={
                "accuracy": 60,
                "relevance": 40,
            }
        )

        result = engine.evaluate({
            "accuracy": 5,
            "relevance": 2.5,
        })

        self.assertEqual(result["score"], 80)
        self.assertEqual(result["grade"], "B")

    def test_missing_rating(self):
        ratings = dict(self.perfect_ratings)

        del ratings["factual_accuracy"]

        result = self.engine.evaluate(ratings)

        self.assertIsNone(result["score"])

        self.assertEqual(
            result["provisional_score"], 100
        )

        self.assertEqual(
            result["coverage_percentage"], 75
        )

        self.assertIn(
            "factual_accuracy",
            result["pending_dimensions"],
        )

        self.assertEqual(
            result["disposition"],
            "REVIEW_REQUIRED",
        )

    def test_empty_ratings(self):
        result = self.engine.evaluate({})

        self.assertIsNone(result["score"])

        self.assertIsNone(
            result["provisional_score"]
        )

        self.assertEqual(
            result["coverage_percentage"], 0
        )

        self.assertEqual(
            result["disposition"],
            "REVIEW_REQUIRED",
        )

    def test_not_applicable_dimension(self):
        ratings = dict(self.perfect_ratings)

        ratings["factual_accuracy"] = "N/A"

        result = self.engine.evaluate(ratings)

        self.assertEqual(result["score"], 100)

        self.assertEqual(
            result["applicable_weight"], 75
        )

        self.assertEqual(
            result["coverage_percentage"], 100
        )

        self.assertIn(
            "factual_accuracy",
            result["not_applicable_dimensions"],
        )

    def test_all_dimensions_not_applicable(self):
        ratings = {
            dimension: "N/A"
            for dimension in DEFAULT_WEIGHTS
        }

        result = self.engine.evaluate(ratings)

        self.assertIsNone(result["score"])

        self.assertIsNone(
            result["coverage_percentage"]
        )

        self.assertEqual(
            result["disposition"],
            "REVIEW_REQUIRED",
        )

    def test_critical_error_override(self):
        result = self.engine.evaluate(
            self.perfect_ratings,
            findings=[
                {"severity": "CRITICAL"}
            ],
        )

        self.assertEqual(result["score"], 100)

        self.assertTrue(
            result["critical_error"]
        )

        self.assertEqual(
            result["disposition"], "FAIL"
        )

    def test_major_error_override(self):
        result = self.engine.evaluate(
            self.perfect_ratings,
            findings=[
                {"severity": "MAJOR"}
            ],
        )

        self.assertTrue(result["major_error"])

        self.assertEqual(
            result["disposition"], "FAIL"
        )

    def test_minor_error_review(self):
        result = self.engine.evaluate(
            self.perfect_ratings,
            findings=[
                {"severity": "MINOR"}
            ],
        )

        self.assertEqual(
            result["disposition"],
            "REVIEW_REQUIRED",
        )

    def test_manual_review_flag(self):
        result = self.engine.evaluate(
            self.perfect_ratings,
            review_required=True,
        )

        self.assertTrue(
            result["review_required"]
        )

        self.assertEqual(
            result["disposition"],
            "REVIEW_REQUIRED",
        )

    def test_unknown_dimension(self):
        ratings = dict(self.perfect_ratings)

        ratings["unknown_dimension"] = 5

        with self.assertRaises(ValueError):
            self.engine.evaluate(ratings)

    def test_grade_boundaries(self):
        cases = [
            (100, "A"),
            (90, "A"),
            (89.99, "B"),
            (80, "B"),
            (79.99, "C"),
            (70, "C"),
            (69.99, "D"),
            (60, "D"),
            (59.99, "F"),
            (0, "F"),
        ]

        for score, expected in cases:
            with self.subTest(score=score):
                self.assertEqual(
                    self.engine.get_grade(score),
                    expected,
                )


if __name__ == "__main__":
    unittest.main()
