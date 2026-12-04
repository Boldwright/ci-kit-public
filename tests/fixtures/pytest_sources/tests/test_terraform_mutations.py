"""Fixture: stands in for n8n-platform tests/test_terraform_mutations.py. Only the docstring matters (never collected)."""


def test_mutation_is_caught(tmp_path, providers, label, file, old, new):
    """Breaking any one decided Cloud SQL setting makes terraform test fail."""
