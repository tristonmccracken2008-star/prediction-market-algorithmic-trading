import json

import pytest

from eventmarket.journal import Journal, JournalCorrupt


def write(path, n=5):
    with Journal(path) as j:
        for i in range(n):
            j.append("X", i, sync=i % 2 == 0, value=i)
        return j.head


def test_reload_gives_the_same_records(tmp_path):
    head = write(tmp_path / "j")
    with Journal(tmp_path / "j") as j:
        assert j.head == head and [r["value"] for r in j.records] == list(range(5))


@pytest.mark.parametrize("change", ["edit", "delete", "swap"])
def test_tampering_is_detected(tmp_path, change):
    path = tmp_path / "j"
    write(path)
    lines = path.read_text().splitlines()
    if change == "edit":
        record = json.loads(lines[2])
        record["value"] = 99
        lines[2] = json.dumps(record)
    elif change == "delete":
        del lines[2]
    else:
        lines[1], lines[2] = lines[2], lines[1]
    path.write_text("\n".join(lines) + "\n")
    with pytest.raises(JournalCorrupt):
        Journal(path)


def test_every_possible_torn_write_is_survivable(tmp_path):
    path = tmp_path / "j"
    write(path, 3)
    raw = path.read_bytes()
    start = raw[:-1].rfind(b"\n") + 1
    for cut in range(start, len(raw)):
        path.write_bytes(raw[:cut])
        with Journal(path) as j:
            assert len(j.records) == (3 if cut == len(raw) - 1 else 2)  # only the newline is missing: still complete
            j.append("AFTER", 9)
        with Journal(path) as j:
            assert j.records[-1]["kind"] == "AFTER"


def test_truncation_needs_the_saved_head(tmp_path):
    path = tmp_path / "j"
    head = write(path)
    path.write_text("".join(line + "\n" for line in path.read_text().splitlines()[:-1]))
    Journal(path).close()  # a shorter chain is still a valid chain
    with pytest.raises(JournalCorrupt):
        Journal(path, expected_head=head)


def test_reserved_fields():
    with pytest.raises(ValueError):
        Journal().append("X", 0, prev="0")
