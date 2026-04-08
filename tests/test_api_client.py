from backend.api_client import available_exchanges, normalize_exchange_name


def test_available_exchanges_provide_metadata():
    entries = available_exchanges()
    ids = {entry.id for entry in entries}
    assert "nestex" in ids
    assert "klingex" in ids
    nestex_label = next(entry.label for entry in entries if entry.id == "nestex")
    assert nestex_label.lower() == "nestex"
    klingex_label = next(entry.label for entry in entries if entry.id == "klingex")
    assert klingex_label.lower() == "klingex"


def test_normalize_exchange_name_handles_none():
    assert normalize_exchange_name("Nestex") == "nestex"
    assert normalize_exchange_name("  Cexius  ") == "cexius"
    assert normalize_exchange_name(None) is None


def test_available_exchanges_includes_cexius():
    entries = available_exchanges()
    ids = {entry.id for entry in entries}
    assert "cexius" in ids


def test_normalize_exchange_name_case_insensitive():
    assert normalize_exchange_name("KlingEx") == "klingex"
    assert normalize_exchange_name("NESTEX") == "nestex"
    assert normalize_exchange_name("Cexius") == "cexius"
