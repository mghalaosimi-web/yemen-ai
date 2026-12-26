from backend.services.tool_runtime import analyze_records


def test_analysis_reports_median_duplicates_and_iqr_outliers():
    values = [1, 2, 3, 4, 5, 6, 7, 8, 100, 100]
    records = [{"group": "A", "amount": value} for value in values]
    result = analyze_records(records)

    stats = result["numeric_statistics"]["amount"]
    assert stats["median"] == 5.5
    assert stats["mean"] == 23.6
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
