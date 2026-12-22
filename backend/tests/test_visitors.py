import pytest

from app.visitors import hash_visitor


@pytest.fixture(autouse=True)
def salt(monkeypatch):
    monkeypatch.setenv("VISITOR_SALT", "test-salt")


def test_hash_hides_the_address():
    code = hash_visitor("203.0.113.5")
    assert code == hash_visitor("203.0.113.5")
    assert code != hash_visitor("203.0.113.6")
    assert "203.0.113.5" not in code


def test_hash_depends_on_the_salt(monkeypatch):
    before = hash_visitor("203.0.113.5")
    monkeypatch.setenv("VISITOR_SALT", "another")
    assert hash_visitor("203.0.113.5") != before


def test_ipv6_addresses_of_one_home_are_one_visitor():
    assert hash_visitor("2001:db8::1") == hash_visitor("2001:db8::ffff")
    assert hash_visitor("2001:db8::1") != hash_visitor("2001:db8:0:1::1")


def test_an_empty_salt_is_refused(monkeypatch):
    monkeypatch.setenv("VISITOR_SALT", "")
    with pytest.raises(RuntimeError, match="VISITOR_SALT"):
        hash_visitor("203.0.113.5")
