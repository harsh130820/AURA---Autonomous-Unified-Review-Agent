
"""
AURA Multi-task Quality Metrics Engine Tests.

Tests text normalization, edit distance, OCR and
transcription metrics, classification accuracy,
object detection, and annotator agreement.
"""

import unittest

from src.metrics import (
    normalize_text,
    safe_divide,
    levenshtein_distance,
    exact_match,
    text_exact_match,
    character_error_rate,
    word_error_rate,
    bounding_box_iou,
    classification_accuracy,
    percentage_agreement,
    cohens_kappa,
)


class TestTextNormalization(unittest.TestCase):

    def test_unicode_normalization(self):
        self.assertEqual(
            normalize_text("e\u0301"),
            "\u00e9",
        )

    def test_case_insensitive(self):
        self.assertEqual(
            normalize_text(
                "HELLO",
                case_sensitive=False,
            ),
            "hello",
        )

    def test_case_sensitive(self):
        self.assertEqual(
            normalize_text("HELLO"),
            "HELLO",
        )

    def test_whitespace_normalization(self):
        self.assertEqual(
            normalize_text(
                "Hello   world",
                collapse_whitespace=True,
            ),
            "Hello world",
        )

    def test_hindi_text(self):
        self.assertEqual(
            normalize_text("नमस्ते"),
            "नमस्ते",
        )

    def test_empty_text(self):
        self.assertEqual(normalize_text(""), "")


class TestSafeDivision(unittest.TestCase):

    def test_normal_division(self):
        self.assertAlmostEqual(
            safe_divide(10, 2), 5.0
        )

    def test_zero_denominator(self):
        self.assertEqual(
            safe_divide(10, 0), 0.0
        )

    def test_custom_default(self):
        self.assertEqual(
            safe_divide(10, 0, default=1.0),
            1.0,
        )


class TestEditDistance(unittest.TestCase):

    def test_identical_strings(self):
        self.assertEqual(
            levenshtein_distance("hello", "hello"),
            0,
        )

    def test_standard_edit_distance(self):
        self.assertEqual(
            levenshtein_distance("kitten", "sitting"),
            3,
        )

    def test_insertion(self):
        self.assertEqual(
            levenshtein_distance("cat", "cart"),
            1,
        )

    def test_deletion(self):
        self.assertEqual(
            levenshtein_distance("cart", "cat"),
            1,
        )

    def test_substitution(self):
        self.assertEqual(
            levenshtein_distance("cat", "bat"),
            1,
        )

    def test_empty_reference(self):
        self.assertEqual(
            levenshtein_distance("", "hello"),
            5,
        )

    def test_empty_prediction(self):
        self.assertEqual(
            levenshtein_distance("hello", ""),
            5,
        )

    def test_both_empty(self):
        self.assertEqual(
            levenshtein_distance("", ""),
            0,
        )


class TestExactMatch(unittest.TestCase):

    def test_identical_values(self):
        self.assertEqual(
            exact_match("hello", "hello"),
            1,
        )

    def test_different_values(self):
        self.assertEqual(
            exact_match("hello", "world"),
            0,
        )

    def test_numeric_values(self):
        self.assertEqual(
            exact_match(10, 10),
            1,
        )

    def test_text_exact_match(self):
        self.assertEqual(
            text_exact_match("hello", "hello"),
            1,
        )

    def test_text_mismatch(self):
        self.assertEqual(
            text_exact_match("hello", "world"),
            0,
        )


class TestCharacterErrorRate(unittest.TestCase):

    def test_perfect_ocr(self):
        self.assertAlmostEqual(
            character_error_rate(
                "hello", "hello"
            ),
            0.0,
        )

    def test_single_character_error(self):
        self.assertAlmostEqual(
            character_error_rate(
                "cat", "bat"
            ),
            1 / 3,
        )

    def test_character_deletion(self):
        self.assertAlmostEqual(
            character_error_rate(
                "abcd", "abc"
            ),
            0.25,
        )

    def test_character_insertion(self):
        self.assertAlmostEqual(
            character_error_rate(
                "abcd", "abcde"
            ),
            0.25,
        )

    def test_hindi_ocr_exact_match(self):
        self.assertAlmostEqual(
            character_error_rate(
                "भारतीय दर्शन",
                "भारतीय दर्शन",
            ),
            0.0,
        )


class TestWordErrorRate(unittest.TestCase):

    def test_perfect_transcription(self):
        self.assertAlmostEqual(
            word_error_rate(
                "this is a test",
                "this is a test",
            ),
            0.0,
        )

    def test_word_substitution(self):
        self.assertAlmostEqual(
            word_error_rate(
                "this is a test",
                "this was a test",
            ),
            0.25,
        )

    def test_word_deletion(self):
        self.assertAlmostEqual(
            word_error_rate(
                "this is a test",
                "this is test",
            ),
            0.25,
        )

    def test_word_insertion(self):
        self.assertAlmostEqual(
            word_error_rate(
                "this is a test",
                "this is a simple test",
            ),
            0.25,
        )

    def test_hindi_transcription(self):
        self.assertAlmostEqual(
            word_error_rate(
                "यह एक परीक्षण है",
                "यह एक परीक्षण है",
            ),
            0.0,
        )


class TestBoundingBoxIoU(unittest.TestCase):

    def test_identical_boxes(self):
        self.assertAlmostEqual(
            bounding_box_iou(
                [0, 0, 10, 10],
                [0, 0, 10, 10],
            ),
            1.0,
        )

    def test_non_overlapping_boxes(self):
        self.assertAlmostEqual(
            bounding_box_iou(
                [0, 0, 10, 10],
                [20, 20, 30, 30],
            ),
            0.0,
        )

    def test_partial_overlap(self):
        self.assertAlmostEqual(
            bounding_box_iou(
                [0, 0, 10, 10],
                [5, 5, 15, 15],
            ),
            25 / 175,
        )

    def test_contained_box(self):
        self.assertAlmostEqual(
            bounding_box_iou(
                [0, 0, 10, 10],
                [2, 2, 8, 8],
            ),
            0.36,
        )

    def test_iou_symmetry(self):
        first = [0, 0, 10, 10]
        second = [5, 5, 15, 15]

        self.assertAlmostEqual(
            bounding_box_iou(first, second),
            bounding_box_iou(second, first),
        )


class TestClassificationAccuracy(unittest.TestCase):

    def test_perfect_accuracy(self):
        self.assertAlmostEqual(
            classification_accuracy(
                ["A", "B", "C"],
                ["A", "B", "C"],
            ),
            1.0,
        )

    def test_partial_accuracy(self):
        self.assertAlmostEqual(
            classification_accuracy(
                ["A", "B", "C", "D"],
                ["A", "B", "X", "D"],
            ),
            0.75,
        )

    def test_zero_accuracy(self):
        self.assertAlmostEqual(
            classification_accuracy(
                ["A", "B"],
                ["X", "Y"],
            ),
            0.0,
        )


class TestAnnotatorAgreement(unittest.TestCase):

    def test_perfect_agreement(self):
        self.assertAlmostEqual(
            percentage_agreement(
                ["A", "B", "A"],
                ["A", "B", "A"],
            ),
            100.0,
        )

    def test_partial_agreement(self):
        self.assertAlmostEqual(
            percentage_agreement(
                ["A", "B", "A", "B"],
                ["A", "B", "B", "B"],
            ),
            75.0,
        )

    def test_perfect_kappa(self):
        self.assertAlmostEqual(
            cohens_kappa(
                ["A", "B", "A", "B"],
                ["A", "B", "A", "B"],
            ),
            1.0,
        )

    def test_chance_level_kappa(self):
        self.assertAlmostEqual(
            cohens_kappa(
                ["A", "A", "B", "B"],
                ["A", "B", "A", "B"],
            ),
            0.0,
        )

    def test_negative_kappa(self):
        self.assertAlmostEqual(
            cohens_kappa(
                ["A", "B", "A", "B"],
                ["B", "A", "B", "A"],
            ),
            -1.0,
        )


if __name__ == "__main__":
    unittest.main()
