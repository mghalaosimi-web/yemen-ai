from backend.services.tool_runtime import analyze_records


def test_analysis_reports_median_duplicates_and_iqr_outliers():
    result = analyze_records(
        [
            {"group": "A", "amount": 1},
            {"group": "A", "amount": 2},
            {"group": "B", "amount": 3},
            {"group": "B", "amount": 100},
            {"group": "B", "amount": 100},
        ]
    )

    stats = result["numeric_statistics"]["amount"]
    assert stats["median"] == 3
    assert stats["mean"] == 41.2
    assert result["duplicate_rows"] == 1
    assert result["outlier_summary"]["amount"]["method"] == "iqr_1_5"
    assert result["outlier_summary"]["amount"]["count"] == 2


def test_analysis_reports_categorical_distribution_and_correlations():
    result = analyze_records(
        [
            {"group": "A", "x": 1, "y": 2},
            {"group": "A", "x": 2, "y": 4},
            {"group": "B", "x": 3, "y": 6},
        ]
    )

    assert result["categorical_summary"]["group"]["unique_count"] == 2
    assert result["categorical_summary"]["group"]["top_values"][0] == {
        "value": "A",
        "count": 2,
    }
    assert result["correlation"]["x"]["y"] == 1.0
