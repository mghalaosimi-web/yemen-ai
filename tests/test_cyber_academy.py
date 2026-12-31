from app.services.cyber_academy import grade_assessment, list_path_catalog


def test_academy_catalog_does_not_expose_answer_keys():
    paths = list_path_catalog()
    assert {path["path_id"] for path in paths} == {
        "foundations", "secure_code", "soc_analyst", "web_security"
    }
    for path in paths:
        for module in path["modules"]:
            assert module["question_count"] == len(module["questions"])
            assert all("answer" not in question for question in module["questions"])


def test_academy_assessment_grades_and_returns_explanations():
    result = grade_assessment(
        "foundations",
        "linux_permissions",
        {"f1": 0, "f2": 1, "f3": 1},
    )
    assert result["score_percent"] == 100
    assert result["passed"] is True
    assert result["total_questions"] == 3
    assert result["practical_scenarios"] == ["linux_permissions_basics"]
    assert len(result["feedback"]) == 3


def test_academy_assessment_allows_partial_answers_but_marks_unanswered_wrong():
    result = grade_assessment("foundations", "linux_permissions", {"f1": 0, "f2": 1})
    assert result["score_percent"] == 67
    assert result["passed"] is True
    assert result["feedback"][2]["correct"] is False


def test_academy_assessment_rejects_unknown_question_and_invalid_choice():
    import pytest

    with pytest.raises(ValueError):
        grade_assessment("foundations", "linux_permissions", {"unknown": 0})
    with pytest.raises(ValueError):
        grade_assessment("foundations", "linux_permissions", {"f1": 99})
