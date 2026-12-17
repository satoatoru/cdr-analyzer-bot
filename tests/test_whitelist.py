from cdr_bot.whitelist import Whitelist


def test_default_deny(tmp_path):
    wl = Whitelist(tmp_path / "w.json", frozenset({1}))
    assert wl.is_allowed(1) and wl.is_admin(1)
    assert not wl.is_allowed(2)  # empty list must NOT mean open access


def test_add_remove_persist(tmp_path):
    path = tmp_path / "sub" / "w.json"
    wl = Whitelist(path, frozenset())
    wl.add(5, "Ann")
    assert Whitelist(path, frozenset()).is_allowed(5)
    assert wl.remove(5) == "Ann" and wl.remove(5) is None
    assert not wl.is_allowed(5)


def test_corrupt_file_means_nobody(tmp_path):
    path = tmp_path / "w.json"
    path.write_text("{broken")
    assert not Whitelist(path, frozenset()).is_allowed(5)
