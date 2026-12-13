import pytest

from llmclient import parse_json, unfence


@pytest.mark.parametrize(
    "text, expected",
    [
        ('{"a": 1}', {"a": 1}),
        ('```json\n{"a": 1}\n```', {"a": 1}),
        ('```JSON\n{"a": 1}\n```', {"a": 1}),
        ('```\n[1, 2]\n```', [1, 2]),
        ('Here you go:\n```json\n{"a": {"b": [1, 2]}}\n```\nThanks!', {"a": {"b": [1, 2]}}),
        ('Sure! The answer is {"frame_id": "1:2", "confidence": 0.9} hope it helps', {"frame_id": "1:2", "confidence": 0.9}),
        ('result: [{"x": "}"}, {"y": "]"}] end', [{"x": "}"}, {"y": "]"}]),
        ('note {not json} then {"a": "b \\" {"}', {"a": 'b " {'}),
        ('```python\nprint(1)\n```\n```json\n{"k": null}\n```', {"k": None}),
        ("  [ ]  ", []),
    ],
)
def test_parse_json_forms(text, expected) -> None:
    assert parse_json(text) == expected


def test_unfence_returns_block() -> None:
    assert unfence('```json\n{"a": 1}\n```') == '{"a": 1}'
    assert unfence('blah {"a": [1]} blah') == '{"a": [1]}'
    assert unfence("no json here") == "no json here"


@pytest.mark.parametrize("text", ["", "nothing", "{broken", '{"a": }', "```json\n{oops\n```"])
def test_parse_json_failure(text) -> None:
    with pytest.raises(ValueError):
        parse_json(text)
