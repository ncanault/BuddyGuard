import pytest

from buddyguard.registry import Registry, RegistryError


def test_add_persists_across_restarts(tmp_path):
    path = tmp_path / "data" / "robots.json"
    robot = Registry(path).add("1er étage", "Buddyguard-Etage1", 8080)
    assert robot["host"] == "buddyguard-etage1"
    assert Registry(path).list() == [robot]


def test_remove(tmp_path):
    registry = Registry(tmp_path / "robots.json")
    robot = registry.add("Cave", "192.168.1.50")
    assert registry.remove(robot["id"]) is True
    assert registry.remove(robot["id"]) is False
    assert Registry(tmp_path / "robots.json").list() == []


def test_duplicate_address_is_refused(tmp_path):
    registry = Registry(tmp_path / "robots.json")
    registry.add("A", "robot", 8080)
    registry.add("même machine, autre port", "robot", 8081)
    with pytest.raises(RegistryError):
        registry.add("B", "ROBOT", 8080)


@pytest.mark.parametrize(
    "name, host, port",
    [
        ("", "robot", 8080),
        (None, "robot", 8080),
        ("A", "", 8080),
        ("A", "robot/evil", 8080),
        ("A", "robot:8080", 8080),
        ("A", "robot", 0),
        ("A", "robot", 70000),
        ("A", "robot", "8080"),
        ("A", "robot", True),
    ],
)
def test_invalid_input_is_refused(tmp_path, name, host, port):
    registry = Registry(tmp_path / "robots.json")
    with pytest.raises(RegistryError):
        registry.add(name, host, port)
    assert registry.list() == []
