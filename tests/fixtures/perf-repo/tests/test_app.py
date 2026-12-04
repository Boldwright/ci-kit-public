import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import app  # noqa: E402


def test_twelve_lookups_return_upper_case_keys():
    """Twelve lookups each return the key in upper case, so every run of the suite emits the same spans (at least five per run, enough for the check to gate time)."""
    assert [app.lookup(f"k{i}") for i in range(12)] == [f"K{i}" for i in range(12)]
