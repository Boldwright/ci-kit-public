"""Each test's docstring goes into junit.xml as a "description" property, so the run page shows it next to the result."""


def pytest_collection_modifyitems(items):
    for item in items:
        doc = " ".join((getattr(getattr(item, "function", None), "__doc__", None) or "").split())
        if doc:
            item.user_properties.append(("description", doc))


# tests/fixtures holds stand-in test sources that junit_summary reads; they are data, not ci-kit's tests.
collect_ignore_glob = ["fixtures/*"]
