from db.database import Database


def test_partial_updates_keep_quoted_values_and_unspecified_fields(tmp_path):
    db = Database(tmp_path / "synthetic.db")
    literal = "Candidate's draft; version (2) -- notes"

    entry_id = db.save_kb_entry(category="experience", text="Original", tags='["test"]')
    assert db.update_kb_entry(entry_id, text=literal)
    entry = db.get_kb_entry(entry_id)
    assert entry["text"] == literal
    assert entry["tags"] == '["test"]'

    preset_id = db.save_preset(name="Original", entry_ids="[1]", template="modern")
    assert db.update_preset(preset_id, name=literal)
    preset = db.get_preset(preset_id)
    assert preset["name"] == literal
    assert preset["entry_ids"] == "[1]"
    assert preset["template"] == "modern"


def test_login_attempt_uses_literal_domain_and_increments_only_selected_counter(tmp_path):
    db = Database(tmp_path / "synthetic.db")
    domain = "test'notes.invalid"
    db.save_portal_credential(domain, "generic", "synthetic", "synthetic")
    db.save_portal_credential("unrelated.invalid", "generic", "synthetic", "synthetic")

    db.record_login_attempt("missing.invalid", success=True)
    db.record_login_attempt(domain, success=False)
    db.record_login_attempt(domain, success=True)
    db.record_login_attempt(domain, success=True)

    selected = db.get_portal_credential_by_domain(domain)
    unrelated = db.get_portal_credential_by_domain("unrelated.invalid")
    assert (selected["login_success_count"], selected["login_failure_count"]) == (2, 1)
    assert (unrelated["login_success_count"], unrelated["login_failure_count"]) == (0, 0)
    assert db.get_portal_credential_by_domain("missing.invalid") is None
