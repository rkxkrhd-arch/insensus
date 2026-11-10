# httpd.py: 화면 앱 번들을 내주는 HTTP 서버와 /healthz (S15P31E111-158)
#
# 포트·주소·설정 키는 인프라가 이미 정해 두었다 (infra/device-config.md §4, infra/scripts/kiosk.sh):
#   backend.port 8000 · backend.healthz /healthz · 화면 앱은 맨 위(/)
# 단말이 부팅하면 크로미움이 대기 화면(infra/kiosk/waiting.html)을 띄우고 2초마다 /healthz 를 찌른다.
# 답하기 시작하면 단말을 다시 켜지 않아도 화면 앱으로 넘어간다 (waiting.html:30~39).
#
# 돌려 보기 (backend/ 에서)
#   .venv/bin/python -m main --name ssafy-02
#   curl -s http://127.0.0.1:8000/healthz   →  {"ok": true, "bundle": true}
#
# 127.0.0.1 로만 듣는다. 키오스크도 배포 스크립트 검증(infra/scripts/deploy.sh:27)도 단말 안에서 찌른다
# ⚠️ 포트를 못 잡으면 예외가 그대로 올라가 백엔드가 안 뜬다. 일부러 그렇게 둔다 —
#    8000 을 쥐고 있는 것은 대개 이미 도는 다른 백엔드이고, 그 위에 하나 더 띄우면 같은 단말 번호로
#    MQTT 에 둘이 붙는다. 노트북에서 여러 개를 띄울 때는 --http-port 로 포트를 달리한다
# ⚠️ 여기서는 파일을 내주는 것까지다. **화면 앱이 붙는 /ws 는 부르는 쪽이 단다** —
#    start(..., ws=...) 에 라우트를 거는 함수를 주면 app 에 더 달아 준다 (device/screen_ws.py).
#    여기서 device/ 를 들이지 않으려는 것이다. REST(/api/*, 설정 저장 · 대화 기록)도 같은 ws 자리로 main.py 가 단다 (device/rest_api.py)

import html
import re
import sys
from pathlib import Path

from aiohttp import web

PORT = 8000  # infra/device-config.md §4 backend.port. 설정 파일에 있으면 그것을 쓴다 (control/settings.py)
HEALTHZ = "/healthz"  # 같은 곳 backend.healthz
HOST = "127.0.0.1"
INDEX = "index.html"
# 번들은 저장소에 없다 (frontend/.gitignore:11). frontend 를 빌드해야 생긴다.
# ⚠️ 단말에서 이 폴더가 어디인지는 아직 못 정했다 — 배포 스크립트 주석은 fe/dist, 저장소 폴더는 frontend/ 다.
#    정해지면 기본값을 고친다. 그때까지는 main.py 의 --bundle 로 가리킨다
BUNDLE = Path(__file__).resolve().parent.parent / "frontend" / "dist"

# healthz 경로에 쓸 수 있는 글자. 설정 파일에서 온 값으로 라우트를 만들기 때문에 좁게 잡는다.
# aiohttp 는 "/he{" 같은 값에 ValueError 를 내고, 그러면 백엔드가 통째로 안 뜬다.
# "/{id}" 처럼 등록은 되지만 맨 위 주소를 전부 먹어 버리는 값도 여기서 걸린다
HEALTHZ_OK = re.compile(r"/[A-Za-z0-9._~/-]+")

# 서버를 내리는 데 쓰는 시간.
# ⚠️ **aiohttp 기본값은 60초다.** 안 주면 붙어 있는 WebSocket 처리기 하나가 안 끝날 때
#    거기서 1분을 기다린다 — 단말은 끝내라는 신호 뒤 **5초 안에** 끝나야 한다
#    (infra/systemd/e111-backend.service:29 TimeoutStopSec=5. 넘으면 강제로 죽는다).
#    ⚠️ 화면 서버 쪽 on_shutdown 에 시한을 걸어도 이 시간은 안 묶인다. aiohttp 가 그 신호를
#       부른 **뒤에** 처리기를 따로 기다린다 (BaseRunner.cleanup). 묶는 자리는 여기 하나다.
#
# ⚠️ **5초는 여기 오기 전에 거의 다 쓰인다.** 끝내는 차례가 이렇다:
#      단말 입출력 닫기          최대 3.5초 (device/device_b.py _PLAY_JOIN_S)
#      떠난다고 브로커에 알리기    최대 1.0초 (control/node.py hang_up 의 PUBACK)
#      여기                    이 값
#    셋을 더하면 3.5 + 1.0 + 0.5 = 5.0 으로 **남는 자리가 없다.** 실제로는 앞의 둘이 거의
#    0 이라 (2026-11-05 교육장 파이: 화면 둘이 붙은 채로 단말 전체가 0.36초) 문제가 안 나지만,
#    최악을 더하면 딱 찬다. 줄이려면 _PLAY_JOIN_S 를 깎거나 TimeoutStopSec 을 늘려야 하는데
#    **둘 다 이 파일 밖의 결정**이다. 여기서는 제 몫을 작게 잡는 데까지 한다
CLEANUP_S = 0.5

# 번들이 없을 때 맨 위에 내주는 안내 화면. 480x320 기준, 대기 화면(infra/kiosk/waiting.html)과 같은 톤.
# 크로미움 404 화면 대신 이것을 보인다 — 키오스크는 /healthz 가 답하는 순간 대기 화면을 버리고
# 맨 위로 넘어오는데(kiosk.sh:46), 거기가 404 면 폴링하던 대기 화면이 사라져 혼자 돌아오지 못한다.
# 이 화면은 같은 주소라서 /healthz 본문을 읽을 수 있다. 대기 화면은 file:// 이라 못 읽는다
NOT_READY_HTML = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=480, initial-scale=1">
<title>화면 앱 없음</title>
<style>
 html,body{height:100%;margin:0;background:#0f1419;color:#e6edf3;
           font-family:system-ui,"Noto Sans CJK KR",sans-serif}
 body{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;text-align:center}
 .id{font-size:40px;font-weight:700;letter-spacing:1px}
 .msg{font-size:20px;color:#9fb0c0}
 .t{font-size:13px;color:#5c6b7a;word-break:break-all;padding:0 12px}
</style></head>
<body>
 <div class="id">__DEVICE__</div>
 <div class="msg">화면 앱이 아직 없습니다</div>
 <div class="msg">번들을 배포하면 자동으로 넘어갑니다</div>
 <div class="t">__BUNDLE__</div>
<script>
 setInterval(async () => {
   try {
     const r = await fetch("__HEALTHZ__", { cache: "no-store" });
     if ((await r.json()).bundle) location.reload();
   } catch (e) { /* 아직 */ }
 }, 2000);
</script>
</body></html>
"""


def not_ready_page(device_id, bundle, healthz):
    """번들이 없을 때 내주는 안내 화면. 단말 번호와 찾던 자리를 보여 준다."""
    # 단말 번호는 설정 파일에서 온 글자다(device.json device_id). 거르지 않고 넣으면 그 파일에
    # 적힌 것이 키오스크 안에서 그대로 돈다. 경로도 같다
    return (NOT_READY_HTML
            .replace("__DEVICE__", html.escape(str(device_id or "E111")))
            .replace("__BUNDLE__", html.escape(str(bundle)))
            .replace("__HEALTHZ__", html.escape(healthz)))


def err(line):
    print(line, file=sys.stderr, flush=True)


def bundle_ready(bundle, served=True):
    """번들을 지금 내줄 수 있나. 폴더와 그 안의 index.html 이 둘 다 있어야 한다.

    served 는 시작할 때 정적 라우트를 달았는지다. 폴더가 아예 없어 라우트를 못 단 단말에서는
    나중에 번들이 생겨도 /assets 를 못 내주므로, 여기서 「있다」고 답하면 거짓말이 된다.
    """
    return served and bundle is not None and (Path(bundle) / INDEX).is_file()


def healthz_path(value, log=err):
    """설정에서 온 healthz 경로를 거른다. 이상하면 한 줄 알리고 기본값으로 돌아간다."""
    ok = isinstance(value, str) and HEALTHZ_OK.fullmatch(value)
    # "/../etc/passwd" 는 글자만 보면 통과한다. 라우트는 달리는데 브라우저·curl 이 주소를 줄여
    # 보내서 영영 안 닿는다 — 아무 말 없이 404 만 나는 자리가 된다
    if ok and {".", ".."} & set(value.split("/")):
        ok = False
    if not ok:
        log(f"healthz 경로가 이상해서 기본값으로 돈다: {value!r} → {HEALTHZ}")
        return HEALTHZ
    return value


def http_port(value, log=err):
    """설정에서 온 포트를 거른다. 0~65535 밖이면 한 줄 알리고 기본값으로 돌아간다.

    공통 설정 검사는 최솟값만 본다(control/settings.py COMMON 의 셋째 칸). 65535 를 넘는 값은
    그대로 여기까지 와서 bind 가 OverflowError 를 낸다 — 백엔드가 통째로 안 뜨고 6초마다
    다시 뜬다. healthz 경로와 같은 종류의 구멍이라 같은 자리에서 막는다
    """
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 65535:
        log(f"포트가 이상해서 기본값으로 돈다: {value!r} → {PORT}")
        return PORT
    return value


async def start(bundle=BUNDLE, port=PORT, healthz=HEALTHZ, host=HOST, device_id="", log=err, ws=None,
                cleanup_s=CLEANUP_S):
    """서버를 띄우고 AppRunner 를 돌려준다. 끝낼 때 `await runner.cleanup()`.

    번들이 없어도 뜬다. 폴더를 가리킨 채로 정적 라우트를 달면 폴더가 없을 때 ValueError 가 나고
    단말 백엔드가 통째로 안 뜬다 — Restart=on-failure·RestartSec=6 이라 6초마다 다시 뜨는
    끝나지 않는 재시작이 된다 (infra/systemd/e111-backend.service:33~34).
    번들은 저장소에 없고 배포 기본 경로(deploy.sh:22 "infra eval backend")에도 없으니
    **번들 없는 단말이 예외가 아니라 지금 기본값이다.**

    ws 를 주면 `ws(app)` 을 한 번 불러 라우트를 더 달게 한다. 화면 앱이 붙는 /ws 와 REST(/api/*)를
    같은 포트에 다는 자리다 - 그래야 화면 앱이 **자기를 내려받은 주소 그대로** ws 로 바꿔 붙는다.
    부르는 자리는 맨 위(/) 뒤이고 번들의 정적 라우트보다 **앞**인데, **순서는 상관없다**
    (그 줄의 주석).

    cleanup_s 는 `runner.cleanup()` 이 **처리기가 끝나기를 기다리는 한도**다 (위 CLEANUP_S).

    번들 유무는 요청마다 다시 본다. 배포가 도는 중에 index.html 이 생기면 다시 띄우지 않아도
    화면 앱으로 넘어간다. 다만 **폴더 자체가 없던 단말은 다시 띄워야 한다** — 정적 라우트를
    시작할 때만 달 수 있어서다. 그때는 /healthz 가 계속 bundle: false 로 답한다.
    """
    healthz = healthz_path(healthz, log)
    port = http_port(port, log)
    bundle = Path(bundle) if bundle is not None else None
    served = bundle is not None and bundle.is_dir()

    app = web.Application()

    async def health(_request):
        # 있고 없고가 똑같이 200 이면 구별이 안 된다. 번들 여부를 답에 적는다
        return web.json_response({"ok": True, "bundle": bundle_ready(bundle, served)})

    async def index(_request):
        # 파일을 여기서 읽는다. FileResponse 로 넘기면 「있나」를 본 뒤 읽기까지 사이에 파일이
        # 사라졌을 때(배포가 dist 를 지우고 다시 푸는 구간) 404 가 나가는데, 그러면 키오스크가
        # 크로미움 404 화면에 갇혀 혼자 못 돌아온다. 맨 위는 작은 파일이라 읽어도 싸다
        if bundle_ready(bundle, served):
            try:
                return web.Response(body=(bundle / INDEX).read_bytes(), content_type="text/html")
            except OSError as e:
                log(f"{bundle / INDEX} 를 못 읽었다 ({type(e).__name__}). 안내 화면을 낸다")
        return web.Response(text=not_ready_page(device_id, bundle, healthz), content_type="text/html")

    app.router.add_get(healthz, health)
    # 맨 위는 index.html, 나머지는 번들 폴더 그대로. 없는 주소는 404 다 - index.html 로 안 돌린다.
    # 없는 주소를 index.html 로 돌리는 것(SPA fallback)은 화면 앱이 그 주소를 받아 제 안에서
    # 화면을 고를 때만 쓸모가 있다. 화면 앱은 라우터·pushState·location.pathname 을 안 써서
    # 돌려 받아도 할 일이 없고, 틀린 주소가 맞는 화면처럼 보이게만 된다
    app.router.add_get("/", index)
    if ws is not None:
        # ⚠️ **아래 정적 라우트보다 뒤에 달아도 된다.** aiohttp 3.10 부터 주소를 뒤에서부터
        #    잘라 가며 찾아서 /ws 가 add_static("/") 보다 먼저 걸린다. 2026-11-04 에 양쪽
        #    순서를 다 세워 보고 확인했다 - 여기 둔 것은 읽는 순서일 뿐 제약이 아니다
        ws(app)
    if served:
        # 폴더 밖으로 나가는 주소를 막는 것은 aiohttp 가 한다. 손으로 짜면 그 자리에 구멍이 난다
        app.router.add_static("/", bundle)

    # access_log 를 끈다. 대기 화면이 2초마다 찌르는 것까지 한 줄씩 남으면 로그가 그것으로 찬다
    runner = web.AppRunner(app, access_log=None, shutdown_timeout=cleanup_s)
    await runner.setup()
    try:
        await web.TCPSite(runner, host, port).start()
    except Exception as e:
        # OSError 만 받으면 안 된다. 주소·포트가 이상하면 다른 예외가 오는데, 그때도 닫아야
        # 띄우다 만 서버가 안 남는다
        await runner.cleanup()
        log(f"{host}:{port} 를 못 잡았다 ({type(e).__name__}: {e}). 이미 도는 백엔드가 있는지 본다")
        raise
    bound = runner.addresses[0][1] if runner.addresses else port  # 0 을 주면 OS 가 골라 준다
    state = "있음" if bundle_ready(bundle, served) else "없음"
    log(f"화면 앱: http://{host}:{bound}/ · {healthz} · 번들 {state} ({bundle})")
    return runner
