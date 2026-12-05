from backend.package_submission import video_assets, video_notes


def test_package_without_videos_neither_ships_nor_mentions_them(tmp_path):
    root = tmp_path / "project"
    (root / "submission").mkdir(parents=True)

    assert video_assets(root) == []
    assert video_notes([]) == ("", "")


def test_videos_added_later_are_shipped_and_listed(tmp_path):
    root = tmp_path / "project"
    (root / "submission" / "video").mkdir(parents=True)
    (root / "submission" / "video" / "demo.mp4").write_bytes(b"film")
    (root / "submission" / "video" / "demo.srt").write_text("captions")
    (root / "submission" / "EkaYantra-walkthrough.mp4").write_bytes(b"walk")

    assets = video_assets(root)
    link, text = video_notes([name for _, name in assets])

    assert [name for _, name in assets] == ["EkaYantra-walkthrough.mp4", "video/demo.mp4", "video/demo.srt"]
    assert 'href="EkaYantra-walkthrough.mp4"' in link
    assert "video/demo.mp4" in text and "demo.srt" not in text


def test_an_extracted_release_finds_videos_beside_the_source_folder(tmp_path):
    root = tmp_path / "release" / "source"
    (root / "submission").mkdir(parents=True)
    (root.parent / "video").mkdir()
    (root.parent / "video" / "demo.mp4").write_bytes(b"film")

    assert [name for _, name in video_assets(root)] == ["video/demo.mp4"]
