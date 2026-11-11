# test_offline_lockdown.py: 외부 접속 끄기 스크립트 시험 (S15P31E111-65)
#
# 돌려 보기
#   .venv/bin/python -m pytest infra/scripts/tests -q
#
# systemctl·nmcli·sudo 는 fake_system.py 가 흉내 낸다. 파일은 E111_ROOT 아래에만 쓴다. 노트북 설정을 건드리지 않는다.
# 진짜 systemd·NetworkManager 위에서 돌린 결과는 infra/offline-lockdown.md §7 에 있다.

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
SCRIPT = SCRIPTS / "offline_lockdown.sh"
NM_CONF = "etc/NetworkManager/conf.d/e111-no-connectivity.conf"
STATE = "var/lib/e111/offline-lockdown.state"
WRITE_WORDS = (" mask ", " unmask ", " disable ", " enable ", " stop ", " start ", "con modify", "reload conf", "sudo tee", "sudo rm", "sudo mkdir")

SYSTEM_MASKED = (
    "systemd-timesyncd.service",
    "apt-daily.timer",
    "apt-daily-upgrade.timer",
    "apt-daily.service",
    "apt-daily-upgrade.service",
    "packagekit.service",
    "wayvnc.service",
    "wayvnc-control.service",
)
GLOBAL_MASKED = ("rpi-connect.service", "rpi-connect-wayvnc.service", "rpi-connect-signin.service", "rpi-connect-signin.path")


def unit(enabled, active="inactive", file=True):
    return {"enabled": enabled, "active": active, "file": file}


def wifi(name, ssid, autoconnect="yes", priority="0", mode="infrastructure"):
    return {
        "connection.id": name,
        "connection.type": "802-11-wireless",
        "connection.autoconnect": autoconnect,
        "connection.autoconnect-priority": priority,
        "802-11-wireless.ssid": ssid,
        "802-11-wireless.mode": mode,
    }


def developer_pi(device):
    """개발 중인 단말: 시간 동기·apt 타이머가 켜져 있고 SSAFY_202 에 자동으로 붙는다."""
    device.update(
        units={
            "system": {
                "systemd-timesyncd.service": unit("enabled", "active"),
                "apt-daily.timer": unit("enabled", "active"),
                "apt-daily-upgrade.timer": unit("enabled", "active"),
                "apt-daily.service": unit("static"),
                "apt-daily-upgrade.service": unit("static"),
                "packagekit.service": unit("static"),
                "wayvnc.service": unit("disabled"),
            },
            "global": {
                "rpi-connect.service": unit("enabled"),
                "rpi-connect-wayvnc.service": unit("enabled"),
                "rpi-connect-signin.path": unit("enabled"),
                "rpi-connect-signin.service": unit("static"),
            },
            "user": {
                "rpi-connect.service": unit("enabled", "active"),
                "rpi-connect-wayvnc.service": unit("enabled", "active"),
                "e111-logship.timer": unit("enabled", "active"),
            },
        },
        profiles={
            "u-ssafy": wifi("SSAFY_202", "SSAFY_202"),
            "u-phone": wifi("PELIKAN", "PELIKAN", priority="5"),
            "u-sta": wifi("e111-sta", "E111", priority="0"),
            "u-ap": wifi("e111-hotspot", "E111", autoconnect="no", mode="ap"),
            "u-wired": {"connection.id": "Wired connection 1", "connection.type": "802-3-ethernet", "connection.autoconnect": "yes"},
        },
    )
    env = device.home / ".config/e111/logship.env"
    env.parent.mkdir(parents=True)
    env.write_text("EC2_HOST=\n", encoding="utf-8")
    common = device.root / "etc/e111/common.json"
    common.parent.mkdir(parents=True)
    common.write_text(json.dumps({"network": {"ssid": "E111"}}), encoding="utf-8")


def writes(device):
    return [c for c in device.calls() if any(w in f" {c} " for w in WRITE_WORDS)]


def files_under(path):
    return sorted(str(p.relative_to(path)) for p in path.rglob("*") if p.is_file())


def test_default_is_plan_and_changes_nothing(device):
    developer_pi(device)
    before = device.load()
    tree = files_under(device.root)
    r = device.run(SCRIPT)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "systemd-timesyncd.service" in r.stdout
    assert device.load() == before
    assert files_under(device.root) == tree
    assert writes(device) == []
    assert (device.home / ".config/e111/logship.env").exists()


def test_plan_subcommand_is_the_same_as_default(device):
    developer_pi(device)
    assert device.run(SCRIPT, "plan").stdout == device.run(SCRIPT).stdout


def test_apply_masks_every_listed_unit(device):
    developer_pi(device)
    r = device.run(SCRIPT, "apply")
    assert r.returncode == 0, r.stdout + r.stderr
    for name in SYSTEM_MASKED:
        assert device.unit("system", name)["enabled"] == "masked", name
    for name in GLOBAL_MASKED:
        assert device.unit("global", name)["enabled"] == "masked", name


def test_apply_stops_what_is_running(device):
    developer_pi(device)
    device.run(SCRIPT, "apply")
    assert device.unit("system", "systemd-timesyncd.service")["active"] == "inactive"
    assert device.unit("system", "apt-daily.timer")["active"] == "inactive"
    assert device.unit("user", "rpi-connect.service")["active"] == "inactive"


def test_apply_masks_units_that_are_not_installed_yet(device):
    developer_pi(device)
    device.run(SCRIPT, "apply")
    assert device.unit("system", "wayvnc-control.service")["enabled"] == "masked"


def test_apply_turns_off_nm_connectivity(device):
    developer_pi(device)
    device.run(SCRIPT, "apply")
    text = (device.root / NM_CONF).read_text(encoding="utf-8")
    assert "[connectivity]" in text and "enabled=false" in text
    assert any("nmcli general reload conf" in c for c in device.calls())


def test_apply_stops_log_shipper_timer_and_cron(device):
    developer_pi(device)
    device.run(SCRIPT, "apply")
    assert device.unit("user", "e111-logship.timer")["enabled"] == "disabled"
    assert device.unit("user", "e111-logship.timer")["active"] == "inactive"
    # 타이머도 cron 도 이 파일이 없으면 아무것도 하지 않는다 (e111-logship main)
    assert not (device.home / ".config/e111/logship.env").exists()
    assert (device.home / ".config/e111/logship.env.off").exists()


def test_second_apply_changes_nothing(device):
    developer_pi(device)
    device.run(SCRIPT, "apply")
    state = (device.root / STATE).read_bytes()
    conf = (device.root / NM_CONF).read_bytes()
    device.clear_calls()
    r = device.run(SCRIPT, "apply")
    assert r.returncode == 0, r.stdout + r.stderr
    assert writes(device) == []
    assert "바뀐 것 없음" in r.stdout
    assert (device.root / STATE).read_bytes() == state
    assert (device.root / NM_CONF).read_bytes() == conf


def test_status_reports_failure_before_and_success_after(device):
    developer_pi(device)
    before = device.run(SCRIPT, "status")
    assert before.returncode == 1
    assert "systemd-timesyncd.service" in before.stdout
    device.run(SCRIPT, "apply")
    after = device.run(SCRIPT, "status")
    assert after.returncode == 0, after.stdout


def test_status_changes_nothing(device):
    developer_pi(device)
    device.run(SCRIPT, "status")
    assert writes(device) == []


@pytest.mark.parametrize(
    "name,scope",
    [("apt-daily.timer", "system"), ("systemd-timesyncd.service", "system"), ("rpi-connect.service", "global"), ("packagekit.service", "system")],
)
def test_status_catches_one_unit_coming_back(device, name, scope):
    developer_pi(device)
    device.run(SCRIPT, "apply")
    state = device.load()
    state["units"][scope][name]["enabled"] = "enabled"
    device.save(state)
    r = device.run(SCRIPT, "status")
    assert r.returncode == 1
    assert name in r.stdout


def test_status_catches_masked_unit_still_running(device):
    developer_pi(device)
    device.run(SCRIPT, "apply")
    state = device.load()
    state["units"]["system"]["systemd-timesyncd.service"]["active"] = "active"
    device.save(state)
    assert device.run(SCRIPT, "status").returncode == 1


def test_status_catches_removed_nm_conf(device):
    developer_pi(device)
    device.run(SCRIPT, "apply")
    (device.root / NM_CONF).unlink()
    assert device.run(SCRIPT, "status").returncode == 1


def test_status_catches_logship_env_back(device):
    developer_pi(device)
    device.run(SCRIPT, "apply")
    (device.home / ".config/e111/logship.env").write_text("x", encoding="utf-8")
    assert device.run(SCRIPT, "status").returncode == 1


def test_status_catches_kiosk_without_flags(device, tmp_path):
    copy = tmp_path / "scripts"
    copy.mkdir()
    shutil.copy(SCRIPT, copy / SCRIPT.name)
    (copy / "kiosk.sh").write_text("exec chromium --kiosk\n", encoding="utf-8")
    developer_pi(device)
    device.run(copy / SCRIPT.name, "apply")
    r = device.run(copy / SCRIPT.name, "status")
    assert r.returncode == 1
    assert "kiosk.sh" in r.stdout


def test_revert_restores_previous_state(device):
    developer_pi(device)
    device.run(SCRIPT, "apply")
    r = device.run(SCRIPT, "revert")
    assert r.returncode == 0, r.stdout + r.stderr
    assert device.unit("system", "systemd-timesyncd.service") == unit("enabled", "active")
    assert device.unit("system", "apt-daily.timer") == unit("enabled", "active")
    assert device.unit("user", "e111-logship.timer") == unit("enabled", "active")
    assert device.unit("global", "rpi-connect.service")["enabled"] == "enabled"
    # 켜 있지 않던 것은 켜지 않는다
    assert device.unit("system", "wayvnc.service") == unit("disabled")
    assert device.unit("system", "wayvnc-control.service")["enabled"] == "not-found"
    assert not (device.root / NM_CONF).exists()
    assert not (device.root / STATE).exists()
    assert (device.home / ".config/e111/logship.env").exists()
    assert not (device.home / ".config/e111/logship.env.off").exists()


def test_revert_turns_on_units_that_need_another_unmasked_first(device):
    # 타이머는 깨울 서비스가, rpi-connect.service 는 Also= 로 딸린 유닛이 먼저 풀려 있어야 한다
    developer_pi(device)
    device.run(SCRIPT, "apply")
    r = device.run(SCRIPT, "revert")
    assert r.returncode == 0, r.stdout
    assert device.unit("system", "apt-daily.timer")["active"] == "active"
    assert device.unit("system", "apt-daily-upgrade.timer")["active"] == "active"
    assert device.unit("global", "rpi-connect-signin.path")["enabled"] == "enabled"
    assert device.unit("global", "rpi-connect-wayvnc.service")["enabled"] == "enabled"


def test_second_revert_changes_nothing(device):
    developer_pi(device)
    device.run(SCRIPT, "apply")
    device.run(SCRIPT, "revert")
    device.clear_calls()
    r = device.run(SCRIPT, "revert")
    assert r.returncode == 0
    assert writes(device) == []


def test_revert_reports_unmask_failure_and_keeps_record(device):
    # wayvnc.service 는 전에 disabled 라 다시 켜지 않는다. 그래서 unmask 실패가 다른 데서 드러나지 않는다
    developer_pi(device)
    device.run(SCRIPT, "apply")
    device.update(unmask_fails=["wayvnc.service"])
    r = device.run(SCRIPT, "revert")
    assert r.returncode == 1, r.stdout
    assert "[안 됨] mask 를 풀지 못함: wayvnc.service" in r.stdout
    assert (device.root / STATE).exists()
    assert device.unit("system", "systemd-timesyncd.service") == unit("enabled", "active")
    # 원인을 고치고 다시 돌리면 남긴 기록으로 끝까지 되돌린다
    device.update(unmask_fails=[])
    r = device.run(SCRIPT, "revert")
    assert r.returncode == 0, r.stdout
    assert device.unit("system", "wayvnc.service") == unit("disabled")
    assert not (device.root / STATE).exists()


def test_revert_keeps_record_when_a_unit_does_not_come_back(device):
    developer_pi(device)
    device.run(SCRIPT, "apply")
    device.update(unmask_fails=["systemd-timesyncd.service"])
    r = device.run(SCRIPT, "revert")
    assert r.returncode == 1, r.stdout
    assert "다시 켜지 못함: systemd-timesyncd.service" in r.stdout
    assert "다 되돌리지 못했다" in r.stdout
    assert (device.root / STATE).exists()
    device.update(unmask_fails=[])
    assert device.run(SCRIPT, "revert").returncode == 0
    assert device.unit("system", "systemd-timesyncd.service") == unit("enabled", "active")
    assert not (device.root / STATE).exists()


def test_revert_keeps_unit_that_was_masked_before_apply(device):
    developer_pi(device)
    state = device.load()
    state["units"]["system"]["apt-daily.timer"] = unit("masked")
    device.save(state)
    device.run(SCRIPT, "apply")
    device.run(SCRIPT, "revert")
    assert device.unit("system", "apt-daily.timer")["enabled"] == "masked"


def test_apply_again_after_apply_does_not_lose_original_state(device):
    developer_pi(device)
    device.run(SCRIPT, "apply")
    device.run(SCRIPT, "apply")
    device.run(SCRIPT, "revert")
    assert device.unit("system", "systemd-timesyncd.service")["enabled"] == "enabled"


def test_masked_but_running_unit_is_stopped_without_recording_it_twice(device):
    developer_pi(device)
    device.run(SCRIPT, "apply")
    state = device.load()
    state["units"]["system"]["systemd-timesyncd.service"]["active"] = "active"
    device.save(state)
    device.run(SCRIPT, "apply")
    assert device.unit("system", "systemd-timesyncd.service")["active"] == "inactive"
    lines = (device.root / STATE).read_text(encoding="utf-8").splitlines()
    assert [x for x in lines if "systemd-timesyncd" in x] == ["unit system systemd-timesyncd.service enabled"]


def test_mask_failure_is_reported_and_others_continue(device):
    developer_pi(device)
    device.update(mask_fails=["apt-daily.timer"])
    r = device.run(SCRIPT, "apply")
    assert r.returncode == 1
    assert "apt-daily.timer" in r.stdout
    assert device.unit("system", "apt-daily-upgrade.timer")["enabled"] == "masked"


def test_missing_user_bus_does_not_stop_apply(device):
    developer_pi(device)
    device.update(no_user_bus=True)
    r = device.run(SCRIPT, "apply")
    assert r.returncode == 0, r.stdout + r.stderr
    assert device.unit("global", "rpi-connect.service")["enabled"] == "masked"
    assert not (device.home / ".config/e111/logship.env").exists()


def test_root_is_refused(device):
    developer_pi(device)
    device.update(uid=0)
    r = device.run(SCRIPT, "apply")
    assert r.returncode == 1
    assert writes(device) == []


def test_unknown_command_is_refused(device):
    assert device.run(SCRIPT, "applly").returncode == 2


# ---- 개발망 프로필 (D-73) ----


def test_apply_without_profiles_option_keeps_dev_network(device):
    developer_pi(device)
    r = device.run(SCRIPT, "apply")
    assert device.load()["profiles"]["u-ssafy"]["connection.autoconnect"] == "yes"
    assert "--profiles" in r.stdout


def test_plan_profiles_warns_about_lost_ssh_and_changes_nothing(device):
    developer_pi(device)
    before = device.load()["profiles"]
    r = device.run(SCRIPT, "plan", "--profiles")
    assert r.returncode == 0
    assert "SSAFY_202" in r.stdout
    assert "SSH" in r.stdout
    assert device.load()["profiles"] == before


def test_apply_profiles_turns_off_only_foreign_wifi(device):
    developer_pi(device)
    r = device.run(SCRIPT, "apply", "--profiles")
    assert r.returncode == 0, r.stdout + r.stderr
    p = device.load()["profiles"]
    assert p["u-ssafy"]["connection.autoconnect"] == "no"
    assert p["u-phone"]["connection.autoconnect"] == "no"
    assert p["u-sta"]["connection.autoconnect"] == "yes"
    assert p["u-ap"]["connection.autoconnect"] == "no"
    assert p["u-wired"]["connection.autoconnect"] == "yes"


def test_apply_profiles_raises_our_station_priority_only(device):
    developer_pi(device)
    device.run(SCRIPT, "apply", "--profiles")
    p = device.load()["profiles"]
    assert p["u-sta"]["connection.autoconnect-priority"] == "100"
    assert p["u-ap"]["connection.autoconnect-priority"] == "0"
    assert p["u-ssafy"]["connection.autoconnect-priority"] == "0"


def test_second_apply_profiles_changes_nothing(device):
    developer_pi(device)
    device.run(SCRIPT, "apply", "--profiles")
    device.clear_calls()
    r = device.run(SCRIPT, "apply", "--profiles")
    assert writes(device) == []
    assert "바뀐 것 없음" in r.stdout


def test_status_checks_profiles_only_when_asked(device):
    developer_pi(device)
    device.run(SCRIPT, "apply")
    assert device.run(SCRIPT, "status").returncode == 0
    r = device.run(SCRIPT, "status", "--profiles")
    assert r.returncode == 1
    assert "SSAFY_202" in r.stdout
    device.run(SCRIPT, "apply", "--profiles")
    assert device.run(SCRIPT, "status", "--profiles").returncode == 0


def test_status_profiles_requires_our_station_on_top(device):
    developer_pi(device)
    device.run(SCRIPT, "apply", "--profiles")
    state = device.load()
    state["profiles"]["u-sta"]["connection.autoconnect-priority"] = "0"
    device.save(state)
    assert device.run(SCRIPT, "status", "--profiles").returncode == 1


def test_revert_restores_profiles(device):
    developer_pi(device)
    device.run(SCRIPT, "apply", "--profiles")
    device.run(SCRIPT, "revert")
    p = device.load()["profiles"]
    assert p["u-ssafy"]["connection.autoconnect"] == "yes"
    assert p["u-phone"]["connection.autoconnect"] == "yes"
    assert p["u-phone"]["connection.autoconnect-priority"] == "5"
    assert p["u-sta"]["connection.autoconnect-priority"] == "0"


def test_revert_survives_a_deleted_profile(device):
    developer_pi(device)
    device.run(SCRIPT, "apply", "--profiles")
    state = device.load()
    del state["profiles"]["u-phone"]
    device.save(state)
    r = device.run(SCRIPT, "revert")
    assert device.load()["profiles"]["u-ssafy"]["connection.autoconnect"] == "yes"
    assert "u-phone" in r.stdout


def test_ssid_comes_from_common_json(device):
    developer_pi(device)
    (device.root / "etc/e111/common.json").write_text(json.dumps({"network": {"ssid": "OTHER"}}), encoding="utf-8")
    state = device.load()
    state["profiles"]["u-field"] = wifi("field", "OTHER")
    device.save(state)
    device.run(SCRIPT, "apply", "--profiles")
    p = device.load()["profiles"]
    assert p["u-field"]["connection.autoconnect"] == "yes"
    assert p["u-field"]["connection.autoconnect-priority"] == "100"


def test_no_secret_is_read_or_kept(device):
    developer_pi(device)
    state = device.load()
    secret = "do-not-print-this-psk"
    state["profiles"]["u-ssafy"]["802-11-wireless-security.psk"] = secret
    device.save(state)
    r = device.run(SCRIPT, "apply", "--profiles")
    assert secret not in r.stdout + r.stderr
    assert secret not in (device.root / STATE).read_text(encoding="utf-8")
    assert not any("--show-secrets" in c or " -s " in f" {c} " or ".psk" in c for c in device.calls())


def test_script_is_valid_bash():
    assert subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True).returncode == 0


# ---- kiosk.sh ----


def kiosk_argv(device, tmp_path, flags="", env=None):
    """진짜 kiosk.sh 를 가짜 chromium·curl 로 돌려 넘기는 인자를 받는다."""
    import socket

    run = tmp_path / "run"
    run.mkdir()
    sock = socket.socket(socket.AF_UNIX)
    sock.bind(str(run / "wayland-0"))
    out = tmp_path / "argv.txt"
    for name, body in (("chromium", f'for a in "$@"; do printf "%s\\n" "$a"; done > "{out}"\n'), ("curl", "exit 0\n")):
        path = device.bin / name
        path.write_text(f"#!/bin/sh\n{body}", encoding="utf-8")
        path.chmod(0o755)
    r = device.run(SCRIPTS / "kiosk.sh", env={"XDG_RUNTIME_DIR": str(run), "E111_KIOSK_FLAGS": flags, "E111_COMMON": "/nonexistent", **(env or {})})
    sock.close()
    assert r.returncode == 0, r.stdout + r.stderr
    return out.read_text(encoding="utf-8").split("\n")


NO_OUTSIDE = "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost"


def test_kiosk_blocks_name_resolution_as_one_argument(device, tmp_path):
    # 플래그와 정책을 다 줘도 Chromium 은 외부 이름을 묻는다. 이 규칙만 0건이었다 (offline-lockdown.md §3)
    assert NO_OUTSIDE in kiosk_argv(device, tmp_path)


def test_kiosk_turns_off_background_requests(device, tmp_path):
    argv = kiosk_argv(device, tmp_path)
    for flag in ("--disable-background-networking", "--disable-component-update", "--disable-extensions"):
        assert flag in argv, flag


def test_kiosk_passes_only_one_disable_features(device, tmp_path):
    # Chromium 은 같은 스위치가 둘이면 마지막 것만 읽는다. 둘로 나누면 앞 목록이 사라진다
    argv = kiosk_argv(device, tmp_path)
    assert len([a for a in argv if a.startswith("--disable-features=")]) == 1


def test_kiosk_turns_off_the_translate_offer_under_both_names(device, tmp_path):
    # 번역 제안 창을 끄는 기능 이름이 TranslateUI 에서 Translate 로 바뀌었다. 옛 이름만 주면 창이 뜬다 (-235)
    (features,) = [a for a in kiosk_argv(device, tmp_path) if a.startswith("--disable-features=")]
    assert {"Translate", "TranslateUI"} <= set(features.split("=", 1)[1].split(","))


def test_kiosk_extra_flags_come_after_the_rule_so_a_measurement_can_empty_it(device, tmp_path):
    argv = kiosk_argv(device, tmp_path, flags="--host-resolver-rules=")
    assert argv.index("--host-resolver-rules=") > argv.index(NO_OUTSIDE)


@pytest.mark.parametrize(
    "url,host",
    [("http://10.42.0.1:8000/", "10.42.0.1"), ("http://ssafy-01.local:8000/x", "ssafy-01.local"), ("http://[fd00::1]:8000/", "[fd00::1]")],
)
def test_kiosk_keeps_the_screen_app_host_reachable(device, tmp_path, url, host):
    argv = kiosk_argv(device, tmp_path, env={"E111_KIOSK_URL": url})
    assert f"{NO_OUTSIDE}, EXCLUDE {host}" in argv


def test_lockdown_status_knows_the_kiosk_rule(device, tmp_path):
    copy = tmp_path / "scripts"
    copy.mkdir()
    shutil.copy(SCRIPT, copy / SCRIPT.name)
    kiosk = (SCRIPTS / "kiosk.sh").read_text(encoding="utf-8")
    (copy / "kiosk.sh").write_text(kiosk.replace("--host-resolver-rules", "--x"), encoding="utf-8")
    developer_pi(device)
    device.run(copy / SCRIPT.name, "apply")
    r = device.run(copy / SCRIPT.name, "status")
    assert r.returncode == 1
    assert "--host-resolver-rules" in r.stdout
