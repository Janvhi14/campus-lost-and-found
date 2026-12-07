from types import SimpleNamespace

from app.matching import text_score, find_matches


def make(title, desc="", category="Bottle"):
    return SimpleNamespace(title=title, description=desc,
                           category=category, image_path=None)


def test_text_score_identical():
    assert text_score("blue steel bottle", "blue steel bottle") > 0.99


def test_text_score_unrelated():
    assert text_score("blue steel bottle", "black leather wallet") < 0.1


def test_text_score_empty():
    assert text_score("", "blue bottle") == 0.0


def test_find_matches_skips_other_categories():
    item = make("Pink steel bottle", "pink bottle with loop")
    same = make("Pink steel bottle", "pink bottle with loop")
    other_cat = make("Pink steel bottle", "pink bottle with loop", category="Bag")
    results = find_matches(item, [same, other_cat], "/tmp")
    assert len(results) == 1
    assert results[0][0] is same


def test_find_matches_sorted_best_first():
    item = make("Pink steel bottle", "pink bottle with loop")
    close = make("Pink steel bottle", "pink bottle with loop lid")
    far = make("Pink thing", "")
    results = find_matches(item, [far, close], "/tmp", threshold=0)
    assert results[0][0] is close
    assert results[0][1]["total"] > results[1][1]["total"]


def test_find_matches_returns_at_most_top():
    item = make("Pink steel bottle", "pink bottle")
    others = [make("Pink steel bottle", "pink bottle") for _ in range(7)]
    assert len(find_matches(item, others, "/tmp", top=5)) == 5


def test_no_photo_uses_text_only():
    item = make("Pink steel bottle", "pink bottle")
    other = make("Pink steel bottle", "pink bottle")
    _, scores = find_matches(item, [other], "/tmp")[0]
    assert scores["used_images"] is False