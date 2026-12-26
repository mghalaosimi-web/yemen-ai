from backend.services.arabic_normalizer import ArabicNormalizer


def test_phrase_dialect_mapping_takes_precedence_over_single_word_mapping():
    result = ArabicNormalizer().normalize("ايش هو النظام")

    assert result.dialect_normalized_query == "ما هو النظام"
    assert result.normalized_text == "ما هو النظام"
    assert "ايش" not in result.search_tokens


def test_yemeni_dialect_words_are_used_in_retrieval_tokens():
    normalizer = ArabicNormalizer()
    result = normalizer.normalize("ابغى شرح لهذا النظام")

    assert result.dialect_normalized_query == "أريد شرح لهذا النظام"
    assert "اريد" in result.search_tokens
    assert "ابغى" not in result.search_tokens


def test_dialect_mapping_preserves_non_dialect_english_and_numbers():
    result = ArabicNormalizer().normalize("ابغى API version 2")

    assert "اريد" in result.search_tokens
    assert "api" in result.search_tokens
    assert "2" in result.normalized_text
