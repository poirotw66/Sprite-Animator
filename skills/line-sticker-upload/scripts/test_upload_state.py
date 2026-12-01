from unittest.mock import MagicMock
from zipfile import ZipFile

import pytest

import batch_submit_sticker_sets as batch
import provision_line_sticker as provision
import submit_line_review as review
import upload_line_zip as upload
from validate_sticker_assets import count_zip_stickers


def make_zip(path, count):
    with ZipFile(path, "w") as archive:
        for name in ["main", "tab", *(f"{i:02}" for i in range(1, count + 1))]:
            archive.writestr(f"{name}.png", b"fixture")


@pytest.mark.parametrize("count", [8, 16, 24, 32, 40])
def test_editor_uses_package_count(tmp_path, count):
    path = tmp_path / "set.zip"
    make_zip(path, count)
    page = MagicMock()
    combo = page.get_by_role.return_value
    combo.count.return_value = 1
    combo.first.input_value.return_value = "16" if count == 40 else "40"
    upload.ensure_sticker_count(page, count_zip_stickers(path))
    combo.first.select_option.assert_called_once_with(str(count))


def test_missing_selector_requires_matching_editor_slots(monkeypatch):
    page = MagicMock()
    page.get_by_role.return_value.count.return_value = 0
    monkeypatch.setattr(upload, "count_filled_sticker_slots", lambda _: (0, 10, []))
    upload.ensure_sticker_count(page, 8)
    with pytest.raises(ValueError, match="Cannot confirm editor count"):
        upload.ensure_sticker_count(page, 40)


def test_legacy_env_and_conflicting_count(tmp_path, monkeypatch):
    path = tmp_path / "set.zip"
    make_zip(path, 16)
    env = tmp_path / "test.env"
    fixture = "LINE_EMAIL=fixture\nLINE_PASSWORD=fixture\n"
    env.write_text(fixture)
    monkeypatch.setattr("sys.argv", ["upload", "--url", "about:blank", "--zip", str(path), "--env", str(env)])
    run = MagicMock()
    monkeypatch.setattr(upload, "run", run)
    upload.main()
    assert run.call_args.kwargs["sticker_count"] == 16
    run.reset_mock()
    env.write_text(fixture + "STICKER_COUNT=40\n")
    with pytest.raises(SystemExit, match="disagrees"):
        upload.main()
    run.assert_not_called()


def test_gapped_package_rejected(tmp_path):
    path = tmp_path / "set.zip"
    make_zip(path, 7)
    with ZipFile(path, "a") as archive:
        archive.writestr("09.png", b"fixture")
    with pytest.raises(ValueError, match="contiguous"):
        count_zip_stickers(path)


def test_batch_refresh_keeps_resume_fields_and_attachment_setting(tmp_path, monkeypatch):
    monkeypatch.setattr(batch, "PROJECT_ROOT", tmp_path)
    path = tmp_path / "set.zip"
    env = tmp_path / "set.env"
    make_zip(path, 24)
    env.write_text("LINE_STICKER_ID=123\nGDRIVE_FOLDER_ID=abc\nGDRIVE_SHARE_URL=link\n"
                   "ATTACH_REVIEW_FILES=false\nSTICKER_COUNT=40\n")
    batch.update_env(env, tmp_path, {}, path, {})
    values = batch.load_env(env)
    assert {k: values[k] for k in ("LINE_STICKER_ID", "GDRIVE_FOLDER_ID", "GDRIVE_SHARE_URL",
                                    "ATTACH_REVIEW_FILES", "STICKER_COUNT")} == {
        "LINE_STICKER_ID": "123", "GDRIVE_FOLDER_ID": "abc", "GDRIVE_SHARE_URL": "link",
        "ATTACH_REVIEW_FILES": "false", "STICKER_COUNT": "24",
    }
    page = MagicMock()
    provision.attach_review_files(page, values)
    assert page.mock_calls == []


@pytest.mark.parametrize(("labels", "expected"), [
    (["等待審核"], "waiting_for_review"), (["審核中"], "waiting_for_review"),
    (["編輯中"], "editing"), ([], None), (["等待審核", "編輯中"], None),
    (["等待審核之後才能變更"], None),
])
def test_only_visible_unambiguous_labels_confirm_status(labels, expected):
    page = MagicMock()

    def matches(text, *, exact):
        assert exact
        elements = [MagicMock() for label in labels if label == text]
        for element in elements:
            element.is_visible.return_value = True
        hidden = MagicMock()
        hidden.is_visible.return_value = False
        locator = MagicMock()
        locator.all.return_value = [hidden, *elements]
        return locator

    page.get_by_text.side_effect = matches
    assert review.detect_review_status(page) == expected


def test_unknown_status_stops_before_submission(monkeypatch):
    page = MagicMock()
    for name in ("ensure_logged_in", "dismiss_overlays", "detect_review_status"):
        monkeypatch.setattr(review, name, lambda *args: None)
    click = MagicMock()
    monkeypatch.setattr(review, "click_submit_button", click)
    assert review.submit(page, {}, "about:blank") == "unknown"
    click.assert_not_called()
