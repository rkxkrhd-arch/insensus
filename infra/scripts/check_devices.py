#!/usr/bin/env python3
"""check_devices.py — 여러 Pi에 ssh로 pi_check.sh를 실행하고 결과를 마크다운 표로 출력.

사용:  uv run --with paramiko scripts/check_devices.py [hosts.json] [-o docs/device-status.md]
       (또는 pip install paramiko 후 python scripts/check_devices.py)
hosts.json 형식은 hosts.example.json 참고. password 생략 시 ~/.ssh 키 또는 프롬프트.
읽기 전용 — 단말에 아무것도 설치/변경하지 않는다.
"""
import argparse, concurrent.futures, datetime, getpass, json, pathlib, sys
try:
    import paramiko
except ImportError:
    sys.exit("paramiko 필요: uv run --with paramiko scripts/check_devices.py")

HERE = pathlib.Path(__file__).resolve().parent
REMOTE = (HERE / "pi_check.sh").read_text(encoding="utf-8")
# 표에 넣을 키 순서 (pi_check.sh의 key 이름)
ROWS = ["host", "user", "model", "os", "kernel", "arch", "uptime",
        "mem_total", "mem_avail", "swap_total", "disk_root", "temp", "throttled",
        "volt_core", "psu_max_mA", "python3", "pip3", "venv_mod", "node", "npm", "git",
        "mosquitto", "hostapd", "dnsmasq", "chromium", "netmgr",
        "wifi_ssid", "wifi_signal", "wifi_country", "ip_wlan0", "ip_eth0",
        "gpio_group", "audio_out", "audio_in", "display",
        "logged_in", "home_dirs", "venvs", "apt_recent", "checked_at"]


def run_one(h, timeout=25):
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        c.connect(h["host"], username=h["user"], password=h.get("password"),
                  timeout=timeout, banner_timeout=timeout, auth_timeout=timeout,
                  look_for_keys=not h.get("password"), allow_agent=not h.get("password"))
        _, out, err = c.exec_command("bash -s", timeout=90)
        out.channel.sendall(REMOTE.encode())
        out.channel.shutdown_write()
        text = out.read().decode(errors="replace")
        e = err.read().decode(errors="replace").strip()
        res = {"_err": e}
        for line in text.splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                res[k] = v.strip()
        return res
    except Exception as ex:
        return {"_err": f"접속 실패: {ex}"}
    finally:
        c.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("hosts", nargs="?", default=str(HERE / "hosts.json"))
    ap.add_argument("-o", "--out", help="마크다운 저장 경로")
    a = ap.parse_args()
    hosts = json.loads(pathlib.Path(a.hosts).read_text(encoding="utf-8"))
    for h in hosts:
        if "password" not in h and not any(
                pathlib.Path.home().joinpath(".ssh", k).exists() for k in ("id_ed25519", "id_rsa")):
            h["password"] = getpass.getpass(f"{h['label']} {h['user']}@{h['host']} password: ")
    with concurrent.futures.ThreadPoolExecutor(len(hosts)) as ex:
        results = list(ex.map(run_one, hosts))
    labels = [h["label"] for h in hosts]
    lines = [f"# 단말 상태 점검 ({datetime.date.today()})", "",
             "| 항목 | " + " | ".join(labels) + " |",
             "|---|" + "---|" * len(labels)]
    for k in ROWS:
        lines.append(f"| {k} | " + " | ".join((r.get(k) or "-") for r in results) + " |")
    errs = [f"- {l}: {r['_err']}" for l, r in zip(labels, results) if r.get("_err")]
    if errs:
        lines += ["", "## 오류/경고", *errs]
    md = "\n".join(lines) + "\n"
    print(md)
    if a.out:
        pathlib.Path(a.out).write_text(md, encoding="utf-8")
        print(f"→ 저장: {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
