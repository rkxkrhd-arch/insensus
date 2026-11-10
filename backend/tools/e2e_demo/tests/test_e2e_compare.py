# test_e2e_compare.py: 두 실측의 report 폴더를 나란히 놓는 부분 (S15P31E111-157)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/tools/e2e_demo -q

import json

from tools.e2e_demo import compare, report


def row(wav, total_ntp, *, last=True, wifi=None, mt_clause=2000, total_end=None):
    """compare 가 읽는 칸만 채운 rows.jsonl 한 줄. 나머지 구간은 None (표에서 "-")."""
    r = {key: None for key, _ in report.SEGMENTS + report.AUDIO}
    r.update(wav=wav, last=last, wifi=wifi, total_ntp=total_ntp, mt_clause=mt_clause, total_end=total_end)
    return r


COUNTS = {"turns": 2, "sent": 2, "received": 2, "lost": 0, "duplicate": 0, "dropped": 0, "played": 2, "failed": 0}


def write_dir(path, rows, counts=COUNTS):
    path.mkdir()
    (path / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (path / "counts.json").write_text(json.dumps(counts), encoding="utf-8")
    return path


def test_side_by_side_median_range_and_difference():
    before = [row("ko01.wav", 6000, total_end=14000), row("ko02.wav", 7000, total_end=15000)]
    after = [row("ko01.wav", 2500, mt_clause=400, total_end=9000), row("ko02.wav", 3500, mt_clause=600)]
    md = compare.table((before, COUNTS), (after, COUNTS), ("앞", "뒤"))
    assert "| total_ntp | 말 끝 → TTS 첫 소리 (NTP) | 6500 | 6000 ~ 7000 | 2 | 3000 | 2500 ~ 3500 | 2 | -3500 |" in md
    assert "| mt_clause | MT 시작 → 첫 구를 TTS 에 | 2000 | 2000 ~ 2000 | 2 | 500 | 400 ~ 600 | 2 | -1500 |" in md
    assert ("| total_end | 말 끝 → 소리 끝 (pw-cat 이 끝난 때, NTP) | 14500 | 14000 ~ 15000 | 2 "
            "| 9000 | 9000 ~ 9000 | 1 | -5500 |") in md
    assert "| stt | 말 끝 → STT 결과 (VAD 0.5초 무음 대기 포함) | - | - ~ - | 0 | - | - ~ - | 0 | - |" in md


def test_sentence_rows_use_last_sentence_only_and_keep_order():
    before = [row("ko02.wav", 7000), row("ko01.wav", 6000), row("ko01.wav", 1, last=False)]
    after = [row("ko01.wav", 2000, total_end=8000), row("ko03.wav", 3000)]
    md = compare.table((before, COUNTS), (after, COUNTS), ("앞", "뒤"))
    assert "| 문장 | total_ntp 앞 | n | total_ntp 뒤 | n | 차이 | total_end 앞 | n | total_end 뒤 | n | 차이 |" in md
    lines = [x for x in md.splitlines() if x.startswith("| ko0")]
    assert lines == ["| ko02.wav | 7000 | 1 | - | 0 | - | - | 0 | - | 0 | - |",
                     "| ko01.wav | 6000 | 1 | 2000 | 1 | -4000 | - | 0 | 8000 | 1 | - |",
                     "| ko03.wav | - | 0 | 3000 | 1 | - | - | 0 | - | 0 | - |"]


def test_clean_drops_rows_hit_by_wifi_gap_on_both_sides():
    before = [row("ko01.wav", 6000), row("ko02.wav", 9000, wifi="ssafy-03 10:00:16.2~10:00:19.1")]
    after = [row("ko01.wav", 2000)]
    md = compare.table((before, COUNTS), (after, COUNTS), ("앞", "뒤"), clean=True)
    assert "| total_ntp | 말 끝 → TTS 첫 소리 (NTP) | 6000 | 6000 ~ 6000 | 1 |" in md
    assert "Wi-Fi 끊김에 걸친 발화 1 (뺌)" in md


def test_counts_line_per_run():
    md = compare.table(([row("ko01.wav", 6000)], COUNTS), ([], {}), ("-141 Gemma", "-157 quickmt"))
    assert "- -141 Gemma: 발언 2 · 보냄 2 · 받음 2 · 잃음 0 · 겹침 0 · 버림 0 · 재생 2 · 실패 0 · Wi-Fi 끊김에 걸친 발화 0" in md
    assert "- -157 quickmt: 발언 - · 보냄 - · 받음 - · 잃음 - · 겹침 - · 버림 - · 재생 - · 실패 - · Wi-Fi 끊김에 걸친 발화 0" in md


def test_main_reads_report_dirs_and_writes_out(tmp_path, capsys):
    a = write_dir(tmp_path / "a", [row("ko01.wav", 6000)])
    b = write_dir(tmp_path / "b", [row("ko01.wav", 2000)])
    out = tmp_path / "compare.md"
    compare.main([str(a), str(b), "--names", "A", "B", "--out", str(out)])
    printed = capsys.readouterr().out
    assert out.read_text(encoding="utf-8") == printed
    assert "| 구간 | 설명 | A 중앙값 | A 범위 | A n | B 중앙값 | B 범위 | B n | 차이 (B − A) |" in printed
    assert "| total_ntp | 말 끝 → TTS 첫 소리 (NTP) | 6000 | 6000 ~ 6000 | 1 | 2000 | 2000 ~ 2000 | 1 | -4000 |" in printed
