from app.services import is_answer_correct, normalize_french


def test_french_normalization_preserves_diacritics():
    assert normalize_french("  ÉTÉ ") == "été"
    assert normalize_french("ou") != normalize_french("où")


def test_answer_checker_ignores_case_and_extra_spaces_but_not_accents():
    assert is_answer_correct("  BONJOUR  ", ["bonjour"])
    assert is_answer_correct("j’aime", ["j’aime", "j'aime"])
    assert not is_answer_correct("ou", ["où"])
