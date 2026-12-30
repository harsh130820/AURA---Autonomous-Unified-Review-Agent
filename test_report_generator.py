"""Automated tests for the AURA report generator."""

import json
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest

from src.report_generator import ReportGenerator, main


@pytest.fixture
def generator():
    return ReportGenerator()


@pytest.fixture
def sample_evaluation():
    return {
        "status": "EVALUATED",
        "datasets": [
            {
                "dataset": "sample_ai_outputs.csv",
                "status": "EVALUATED",
                "validation": {},
                "results": [
                    {
                        "record_id": "LLM-001",
                        "task_type": "llm_evaluation",
                        "disposition": "PASS",
                        "findings": [],
                        "metrics": {"accuracy": 1.0},
                        "review_required": False,
                    },
                    {
                        "record_id": "LLM-002",
                        "task_type": "llm_evaluation",
                        "disposition": "FAIL",
                        "findings": [
                            {
                                "severity": "MAJOR",
                                "category": "FACTUAL_ERROR",
                                "message": "Incorrect factual claim.",
                            }
                        ],
                        "metrics": {},
                        "review_required": False,
                    },
                    {
                        "record_id": "OCR-001",
                        "task_type": "ocr",
                        "disposition": "REVIEW_REQUIRED",
                        "findings": [
                            {
                                "severity": "MINOR",
                                "category": "TEXT_ERROR",
                                "message": "Possible transcription error.",
                            }
                        ],
                        "metrics": {"cer": 0.05},
                        "review_required": True,
                        "review_reasons": [
                            "Human verification required."
                        ],
                    },
                ],
            }
        ],
    }


class TestReportFormatting:

    def test_timestamp_is_valid_utc(self, generator):
        timestamp = datetime.fromisoformat(
            generator.timestamp()
        )

        assert timestamp.utcoffset() == timedelta(0)

    def test_format_none(self, generator):
        assert generator.format_value(None) == "N/A"

    def test_format_numeric_value(self, generator):
        assert generator.format_value(95.5) == "95.5"

    def test_format_unicode(self, generator):
        assert generator.format_value("हिन्दी") == "हिन्दी"

    def test_format_markdown_characters(self, generator):
        result = generator.format_value(
            "<script>|`[text]\nnext"
        )

        assert "&lt;script&gt;" in result
        assert "&#124;" in result
        assert "&#96;" in result
        assert "&#91;text&#93;" in result
        assert "\n" not in result

    def test_format_dictionary(self, generator):
        result = generator.format_value(
            {"accuracy": 0.95}
        )

        assert '"accuracy": 0.95' in result

    def test_format_list(self, generator):
        result = generator.format_value(["Hindi", "English"])

        assert "Hindi" in result
        assert "English" in result


class TestRecordCollection:

    def test_collect_records(
        self, generator, sample_evaluation
    ):
        records = generator.collect_records(
            sample_evaluation
        )

        assert len(records) == 3
        assert records[0]["record_id"] == "LLM-001"
        assert records[0]["dataset"] == "sample_ai_outputs.csv"

    def test_empty_record_collection(self, generator):
        assert generator.collect_records({}) == []

    def test_duplicate_records_rejected(
        self, generator, sample_evaluation
    ):
        results = sample_evaluation["datasets"][0]["results"]
        results.append(dict(results[0]))

        with pytest.raises(
            ValueError, match="Duplicate evaluation record"
        ):
            generator.collect_records(sample_evaluation)

    def test_same_id_in_different_datasets(self, generator):
        evaluation = {
            "datasets": [
                {
                    "dataset": "dataset_a",
                    "results": [{"record_id": "001"}],
                },
                {
                    "dataset": "dataset_b",
                    "results": [{"record_id": "001"}],
                },
            ]
        }

        records = generator.collect_records(evaluation)

        assert len(records) == 2

    def test_collection_does_not_modify_source(
        self, generator, sample_evaluation
    ):
        generator.collect_records(sample_evaluation)

        original = sample_evaluation["datasets"][0]["results"][0]

        assert "dataset" not in original


class TestHumanRatings:

    def test_no_human_ratings(
        self, generator, sample_evaluation
    ):
        records = generator.collect_records(sample_evaluation)

        enriched = generator.apply_human_ratings(records, [])

        assert len(enriched) == 3
        assert enriched[0]["human_evaluation"] is None
        assert enriched[0]["final_disposition"] == "PASS"

    def test_duplicate_human_ratings(
        self, generator, sample_evaluation
    ):
        records = generator.collect_records(sample_evaluation)

        rating = {
            "dataset": "sample_ai_outputs.csv",
            "record_id": "LLM-001",
            "ratings": {},
        }

        with pytest.raises(
            ValueError, match="Duplicate human rating"
        ):
            generator.apply_human_ratings(
                records, [rating, dict(rating)]
            )

    def test_unknown_human_rating(
        self, generator, sample_evaluation
    ):
        records = generator.collect_records(sample_evaluation)

        ratings = [
            {
                "dataset": "unknown.csv",
                "record_id": "UNKNOWN",
                "ratings": {},
            }
        ]

        with pytest.raises(
            ValueError, match="Ratings reference unknown records"
        ):
            generator.apply_human_ratings(records, ratings)

    def test_human_scoring_integration(
        self, generator, sample_evaluation, monkeypatch
    ):
        records = generator.collect_records(sample_evaluation)

        mock_evaluate = Mock(
            return_value={
                "score": 95.0,
                "disposition": "PASS",
            }
        )

        monkeypatch.setattr(
            generator.scoring_engine,
            "evaluate",
            mock_evaluate,
        )

        ratings = [
            {
                "dataset": "sample_ai_outputs.csv",
                "record_id": "LLM-001",
                "ratings": {"accuracy": 5},
            }
        ]

        enriched = generator.apply_human_ratings(
            records, ratings
        )

        assert enriched[0]["human_evaluation"]["score"] == 95.0
        assert enriched[0]["final_disposition"] == "PASS"

        mock_evaluate.assert_called_once_with(
            ratings={"accuracy": 5},
            findings=[],
            review_required=False,
        )

    def test_automated_failure_is_preserved(
        self, generator, sample_evaluation, monkeypatch
    ):
        records = generator.collect_records(sample_evaluation)

        monkeypatch.setattr(
            generator.scoring_engine,
            "evaluate",
            Mock(
                return_value={
                    "score": 100.0,
                    "disposition": "PASS",
                }
            ),
        )

        ratings = [
            {
                "dataset": "sample_ai_outputs.csv",
                "record_id": "LLM-002",
                "ratings": {"accuracy": 5},
            }
        ]

        enriched = generator.apply_human_ratings(
            records, ratings
        )

        assert enriched[1]["final_disposition"] == "FAIL"

    def test_human_findings_are_combined(
        self, generator, sample_evaluation, monkeypatch
    ):
        records = generator.collect_records(sample_evaluation)

        mock_evaluate = Mock(
            return_value={
                "score": 60.0,
                "disposition": "FAIL",
            }
        )

        monkeypatch.setattr(
            generator.scoring_engine,
            "evaluate",
            mock_evaluate,
        )

        human_finding = {
            "severity": "MAJOR",
            "category": "CONTEXT_ERROR",
            "message": "Context mismatch.",
        }

        ratings = [
            {
                "dataset": "sample_ai_outputs.csv",
                "record_id": "LLM-002",
                "ratings": {},
                "findings": [human_finding],
                "review_required": True,
            }
        ]

        enriched = generator.apply_human_ratings(
            records, ratings
        )

        assert len(enriched[1]["findings"]) == 2
        assert human_finding in enriched[1]["findings"]
        assert mock_evaluate.call_args.kwargs[
            "review_required"
        ] is True


class TestQualitySummary:

    def test_summary_statistics(
        self, generator, sample_evaluation
    ):
        report = generator.generate(sample_evaluation)
        summary = report["summary"]

        assert summary["total_records"] == 3
        assert summary["passed"] == 1
        assert summary["failed"] == 1
        assert summary["pending_review"] == 1
        assert summary["pass_rate"] == pytest.approx(33.33)
        assert summary["failure_rate"] == pytest.approx(33.33)

    def test_severity_distribution(
        self, generator, sample_evaluation
    ):
        summary = generator.generate(
            sample_evaluation
        )["summary"]

        assert summary["total_findings"] == 2
        assert summary["severity_distribution"] == {
            "MAJOR": 1,
            "MINOR": 1,
        }

    def test_error_distribution(
        self, generator, sample_evaluation
    ):
        summary = generator.generate(
            sample_evaluation
        )["summary"]

        assert summary["error_distribution"] == {
            "FACTUAL_ERROR": 1,
            "TEXT_ERROR": 1,
        }

    def test_empty_summary(self, generator):
        summary = generator.build_summary([])

        assert summary["total_records"] == 0
        assert summary["pass_rate"] is None
        assert summary["failure_rate"] is None
        assert summary["average_human_quality_score"] is None

    def test_average_human_score(self, generator):
        records = [
            {
                "final_disposition": "PASS",
                "human_evaluation": {"score": 90.0},
            },
            {
                "final_disposition": "PASS",
                "human_evaluation": {"score": 80.0},
            },
            {
                "final_disposition": "REVIEW_REQUIRED",
                "human_evaluation": {"score": None},
            },
        ]

        summary = generator.build_summary(records)

        assert summary["human_scored_records"] == 2
        assert summary["average_human_quality_score"] == 85.0

    def test_zero_score_is_included(self, generator):
        records = [
            {
                "final_disposition": "FAIL",
                "human_evaluation": {"score": 0},
            }
        ]

        summary = generator.build_summary(records)

        assert summary["human_scored_records"] == 1
        assert summary["average_human_quality_score"] == 0


class TestTaskSummary:

    def test_task_wise_statistics(
        self, generator, sample_evaluation
    ):
        report = generator.generate(sample_evaluation)
        tasks = report["task_summary"]

        assert tasks["llm_evaluation"]["total"] == 2
        assert tasks["llm_evaluation"]["passed"] == 1
        assert tasks["llm_evaluation"]["failed"] == 1
        assert tasks["llm_evaluation"]["pass_rate"] == 50.0

        assert tasks["ocr"]["total"] == 1
        assert tasks["ocr"]["pending_review"] == 1
        assert tasks["ocr"]["pass_rate"] == 0.0

    def test_empty_task_summary(self, generator):
        assert generator.build_task_summary([]) == {}


class TestRecommendations:

    def test_error_based_recommendations(
        self, generator, sample_evaluation
    ):
        report = generator.generate(sample_evaluation)

        recommendations = " ".join(
            report["recommendations"]
        ).lower()

        assert "major" in recommendations
        assert "minor" in recommendations
        assert "pending" in recommendations
        assert "human evaluation" in recommendations

    def test_critical_error_recommendation(self, generator):
        summary = generator.build_summary(
            [
                {
                    "final_disposition": "FAIL",
                    "findings": [
                        {
                            "severity": "CRITICAL",
                            "category": "SAFETY_ERROR",
                        }
                    ],
                }
            ]
        )

        recommendations = generator.build_recommendations(
            summary
        )

        assert any(
            "critical" in item.lower()
            for item in recommendations
        )

    def test_validation_failure_recommendation(self, generator):
        summary = generator.build_summary([])

        recommendations = generator.build_recommendations(
            summary, validation_failed=True
        )

        assert any(
            "validation errors" in item.lower()
            for item in recommendations
        )

    def test_default_recommendation(self, generator):
        summary = generator.build_summary([])

        recommendations = generator.build_recommendations(
            summary
        )

        assert any(
            "periodic sampling" in item.lower()
            for item in recommendations
        )


class TestReportGeneration:

    def test_complete_report(
        self, generator, sample_evaluation
    ):
        report = generator.generate(sample_evaluation)

        assert report["project"] == "AURA"
        assert report["report_type"] == "AI Quality Audit"
        assert report["report_status"] == "GENERATED"
        assert report["evaluation_status"] == "EVALUATED"
        assert len(report["records"]) == 3
        assert report["limitations"]

    def test_empty_report(self, generator):
        report = generator.generate(
            {"status": "EVALUATED", "datasets": []}
        )

        assert report["report_status"] == "NO_RECORDS"

    def test_invalid_report(self, generator):
        report = generator.generate(
            {"status": "VALIDATION_FAILED", "datasets": []}
        )

        assert report["report_status"] == "PARTIAL_OR_INVALID"

    def test_dataset_validation_preserved(
        self, generator, sample_evaluation
    ):
        report = generator.generate(sample_evaluation)

        assert report["dataset_validation"][0]["dataset"] == (
            "sample_ai_outputs.csv"
        )

        assert report["dataset_validation"][0]["status"] == (
            "EVALUATED"
        )

    def test_markdown_report_sections(
        self, generator, sample_evaluation
    ):
        report = generator.generate(sample_evaluation)
        markdown = generator.to_markdown(report)

        expected_sections = [
            "Executive Summary",
            "Dataset Validation",
            "Task-wise Quality Analysis",
            "Error Severity Distribution",
            "Error Category Distribution",
            "Record-level Evaluation",
            "Detailed Findings and Metrics",
            "Improvement Recommendations",
            "Limitations",
        ]

        for section in expected_sections:
            assert section in markdown

        assert "LLM-001" in markdown
        assert "FACTUAL_ERROR" in markdown
        assert "Human verification required." in markdown


class TestReportExport:

    def test_save_markdown_and_json(
        self, generator, sample_evaluation, tmp_path
    ):
        report = generator.generate(sample_evaluation)

        paths = generator.save(report, tmp_path)

        markdown_path = Path(paths["markdown"])
        json_path = Path(paths["json"])

        assert markdown_path.exists()
        assert json_path.exists()

        assert markdown_path.name == "quality_report.md"
        assert json_path.name == "quality_report.json"

        saved_report = json.loads(
            json_path.read_text(encoding="utf-8")
        )

        assert saved_report == report

        markdown = markdown_path.read_text(
            encoding="utf-8"
        )

        assert "AURA" in markdown

    def test_nested_output_directory(
        self, generator, sample_evaluation, tmp_path
    ):
        report = generator.generate(sample_evaluation)

        output_dir = tmp_path / "nested" / "reports"

        paths = generator.save(report, output_dir)

        assert output_dir.is_dir()
        assert Path(paths["json"]).exists()

    def test_non_finite_values_rejected(
        self, generator, sample_evaluation, tmp_path
    ):
        report = generator.generate(sample_evaluation)
        report["summary"]["pass_rate"] = float("nan")

        with pytest.raises(ValueError):
            generator.save(report, tmp_path)


class TestReportCLI:

    def test_cli_success(
        self, sample_evaluation, tmp_path,
        monkeypatch, capsys
    ):
        monkeypatch.setattr(
            "src.report_generator.QualityChecker",
            Mock(
                return_value=Mock(
                    evaluate_all=Mock(
                        return_value=sample_evaluation
                    )
                )
            ),
        )

        monkeypatch.setattr(
            "sys.argv",
            [
                "report_generator",
                "--output-dir",
                str(tmp_path),
            ],
        )

        assert main() == 0

        output = json.loads(capsys.readouterr().out)

        assert output["status"] == "GENERATED"
        assert (tmp_path / "quality_report.json").exists()

    def test_cli_empty_report(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.setattr(
            "src.report_generator.QualityChecker",
            Mock(
                return_value=Mock(
                    evaluate_all=Mock(
                        return_value={
                            "status": "EVALUATED",
                            "datasets": [],
                        }
                    )
                )
            ),
        )

        monkeypatch.setattr(
            "sys.argv",
            [
                "report_generator",
                "--output-dir",
                str(tmp_path),
            ],
        )

        assert main() == 1

    def test_cli_invalid_ratings(
        self, sample_evaluation, tmp_path,
        monkeypatch, capsys
    ):
        ratings_file = tmp_path / "ratings.json"
        ratings_file.write_text(
            '{"invalid": true}',
            encoding="utf-8",
        )

        monkeypatch.setattr(
            "src.report_generator.QualityChecker",
            Mock(
                return_value=Mock(
                    evaluate_all=Mock(
                        return_value=sample_evaluation
                    )
                )
            ),
        )

        monkeypatch.setattr(
            "sys.argv",
            [
                "report_generator",
                "--ratings",
                str(ratings_file),
                "--output-dir",
                str(tmp_path),
            ],
        )

        assert main() == 2

        assert "Human ratings must be a JSON list" in (
            capsys.readouterr().err
        )

    def test_cli_exception_handling(
        self, monkeypatch, capsys
    ):
        monkeypatch.setattr(
            "src.report_generator.QualityChecker",
            Mock(side_effect=RuntimeError("Test failure")),
        )

        monkeypatch.setattr(
            "sys.argv", ["report_generator"]
        )

        assert main() == 2

        assert "AURA report generation failed" in (
            capsys.readouterr().err
        )
