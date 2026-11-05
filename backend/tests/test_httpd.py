# test_httpd.py: 화면 앱 번들을 내주는 HTTP 서버 시험 (S15P31E111-158)
#
# 돌려 보기
#   .venv/bin/python -m pytest backend/tests/test_httpd.py -q
#
# 포트는 0 으로 띄운다 — 비어 있는 것을 OS 가 골라 준다. 8000 을 쓰면 진짜 백엔드와 부딪힌다.
# 번들은 시험마다 tmp_path 에 만든다. 저장소에는 번들이 없다 (frontend/.gitignore:11)

import asyncio
import json
import time
from pathlib import Path

import pytest
from aiohttp import ClientSession

import httpd
from control.settings import COMMON

INDEX_NAME = httpd.INDEX

JS = "export const a = 1\n"
CSS = "body { margin: 0 }\n"
SVG = '<svg xmlns="http://www.w3.org/2000/svg"></svg>\n'


def make_bundle(root, index=True):
    """진짜 빌드 결과와 같은 모양으로 만든다 (2026-11-03 frontend 빌드 확인):
    맨 위에 index.html·v2.html·favicon.svg, 그 밑에 assets/ 가 있다."""
    dist = root / "dist"
    (dist / "assets").mkdir(parents=True)
    if index:
        (dist / "index.html").write_text('<!doctype html><div id="root"></div>', encoding="utf-8")
    (dist / "v2.html").write_text("<!doctype html>V2", encoding="utf-8")
    (dist / "favicon.svg").write_text(SVG, encoding="utf-8")
    (dist / "assets" / "main.js").write_text(JS, encoding="utf-8")
    (dist / "assets" / "main.css").write_text(CSS, encoding="utf-8")
    (root / "secret.txt").write_text("SECRET", encoding="utf-8")  # 번들 폴더 밖
    return dist


def serve(bundle, scenario, **kw):
    """서버를 띄우고 scenario(get) 를 돌린 뒤 닫는다. (scenario 가 돌려준 것, 서버가 남긴 줄)."""
    lines = []

    async def run():
        runner = await httpd.start(bundle, port=0, log=lines.append, **kw)
        base = f"http://127.0.0.1:{runner.addresses[0][1]}"
        try:
            async with ClientSession() as session:
                async def get(path):
                    async with session.get(base + path, allow_redirects=False) as r:
                        return r.status, r.headers.get("Content-Type", ""), await r.text()

                return await scenario(get)
        finally:
            await runner.cleanup()

    return asyncio.run(run()), lines


@pytest.fixture
def bundle(tmp_path):
    return make_bundle(tmp_path)


def test_맨_위로_들어가면_화면_앱이_나온다(bundle):
    async def scenario(get):
        return await get("/")

    (status, kind, body), _ = serve(bundle, scenario)
    assert status == 200
    assert kind.startswith("text/html")
    assert 'id="root"' in body


def test_js_와_css_가_제_타입으로_나간다(bundle):
    # 틀려도 서버는 200 을 적고 화면만 하얘진다. 그래서 타입을 눈으로 본다 (-158 4-3절)
    async def scenario(get):
        return [await get(p) for p in ("/assets/main.js", "/assets/main.css", "/favicon.svg")]

    got, _ = serve(bundle, scenario)
    assert [(s, k.split(";")[0]) for s, k, _ in got] == [
        (200, "text/javascript"),
        (200, "text/css"),
        (200, "image/svg+xml"),
    ]
    assert [b for _, _, b in got] == [JS, CSS, SVG]


def test_healthz_가_번들이_있다고_답한다(bundle):
    async def scenario(get):
        return await get("/healthz")

    (status, kind, body), _ = serve(bundle, scenario)
    assert (status, json.loads(body)) == (200, {"ok": True, "bundle": True})
    assert kind.startswith("application/json")


def test_번들이_없어도_서버는_뜨고_healthz_가_없다고_답한다(tmp_path):
    # 번들 폴더를 가리킨 채 라우트를 달면 폴더가 없을 때 예외가 난다. 그러면 단말 백엔드가 통째로
    # 안 뜨고 systemd 가 계속 다시 띄운다 (-158 4-1절)
    async def scenario(get):
        return await get("/healthz"), await get("/")

    (health, top), _ = serve(tmp_path / "없는-번들", scenario, device_id="ssafy-03")
    assert (health[0], json.loads(health[2])) == (200, {"ok": True, "bundle": False})
    assert top[0] == 200  # 404 면 키오스크가 크로미움 404 화면에 갇힌다


def test_번들이_없을_때_맨_위는_단말_번호가_든_안내_화면이다(tmp_path):
    async def scenario(get):
        return await get("/")

    (status, kind, body), _ = serve(tmp_path / "없는-번들", scenario, device_id="ssafy-03", healthz="/hz")
    assert status == 200
    assert kind.startswith("text/html")
    assert "ssafy-03" in body and "화면 앱이 아직 없습니다" in body
    assert "없는-번들" in body  # 어느 자리를 찾고 있었는지 보여 준다
    assert '"/hz"' in body  # 스스로 다시 보는 주소. 설정에서 바꾼 값을 따라간다


def test_폴더는_있는데_index_가_없으면_번들이_없는_것이다(tmp_path):
    async def scenario(get):
        return await get("/healthz"), await get("/"), await get("/assets/main.js")

    (health, top, asset), _ = serve(make_bundle(tmp_path, index=False), scenario)
    assert json.loads(health[2])["bundle"] is False
    assert top[0] == 200  # 안내 화면
    assert asset[0] == 200  # 폴더가 있으니 그 안의 파일은 그대로 내준다


def test_배포가_끝나면_다시_띄우지_않아도_화면_앱으로_넘어간다(tmp_path):
    """번들 유무를 요청마다 다시 본다. 안내 화면이 2초마다 healthz 를 보고 새로고침한다."""
    dist = make_bundle(tmp_path, index=False)

    async def scenario(get):
        before = await get("/healthz"), await get("/")
        (dist / "index.html").write_text('<!doctype html><div id="root"></div>', encoding="utf-8")
        return before, (await get("/healthz"), await get("/"))

    (before, after), _ = serve(dist, scenario)
    assert json.loads(before[0][2])["bundle"] is False
    assert "화면 앱이 아직 없습니다" in before[1][2]
    assert json.loads(after[0][2])["bundle"] is True
    assert 'id="root"' in after[1][2]


def test_폴더_자체가_없던_단말은_번들이_생겨도_다시_띄워야_한다(tmp_path):
    """정적 라우트는 시작할 때만 달 수 있다. 못 내주면서 「있다」고 답하면 거짓말이다."""
    late = tmp_path / "늦게-생기는-번들"

    async def scenario(get):
        (late / "assets").mkdir(parents=True)
        (late / "index.html").write_text("APP", encoding="utf-8")
        (late / "assets" / "main.js").write_text(JS, encoding="utf-8")
        return await get("/healthz"), await get("/"), await get("/assets/main.js")

    (health, top, asset), _ = serve(late, scenario)
    assert json.loads(health[2])["bundle"] is False
    assert "화면 앱이 아직 없습니다" in top[2]
    assert asset[0] == 404


def test_번들_폴더_밖은_안_나간다(bundle):
    async def scenario(get):
        return [await get(p) for p in ("/assets/../../secret.txt", "/..%2f..%2fsecret.txt", "//etc/hostname")]

    got, _ = serve(bundle, scenario)
    assert [s for s, _, _ in got] == [404, 404, 404]
    assert not [b for _, _, b in got if "SECRET" in b]


def test_없는_주소는_404_다_index_로_안_돌린다(bundle):
    # 화면이 두 장(index.html·v2.html)이라 어느 쪽으로 돌릴지 답이 없다 (-158 4-2절)
    async def scenario(get):
        return await get("/없는/주소"), await get("/v2.html")

    (missing, v2), _ = serve(bundle, scenario)
    assert missing[0] == 404
    assert (v2[0], v2[2]) == (200, "<!doctype html>V2")  # 번들 폴더에 있는 것은 그대로 나간다


def test_healthz_경로를_설정에서_받는다(bundle):
    async def scenario(get):
        return await get("/hz"), await get("/healthz")

    (custom, standard), _ = serve(bundle, scenario, healthz="/hz")
    assert (custom[0], json.loads(custom[2])["ok"]) == (200, True)
    assert standard[0] == 404


@pytest.mark.parametrize("bad", ["healthz", "", "/", None, 8000, "/he{", "/{id}", "/h z", "/a*b",
                                 "/../etc/passwd", "/a/./b", "/.."])
def test_healthz_경로가_이상하면_알리고_기본값으로_돈다(bundle, bad):
    # "/" 면 맨 위와 같은 자리라 라우트가 겹친다. 겹치면 서버가 뜨다 말고 예외가 난다
    # "/he{" 는 aiohttp 가 ValueError 를 내고, 그러면 단말이 6초마다 다시 뜬다
    # "/{id}" 는 등록은 되는데 /favicon.svg 같은 맨 위 주소를 전부 healthz 로 먹는다
    # "/../etc/passwd" 는 라우트가 달리는데 주소가 줄어들어 영영 안 닿는다 — 조용한 404 가 된다
    async def scenario(get):
        return await get("/healthz"), await get("/")

    (health, top), lines = serve(bundle, scenario, healthz=bad)
    assert json.loads(health[2])["bundle"] is True
    assert top[0] == 200
    assert [line for line in lines if "기본값으로 돈다" in line]


def test_닫으면_포트를_해제한다(bundle):
    async def run():
        runner = await httpd.start(bundle, port=0, log=lambda line: None)
        port = runner.addresses[0][1]
        await runner.cleanup()
        with pytest.raises(OSError):  # 아무도 안 듣는다
            _, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.close()

    asyncio.run(run())


def test_공통_설정의_기본값이_서버_기본값과_같다():
    # 두 곳에 적힌 수다. 어긋나면 설정 파일이 없는 단말과 있는 단말이 다른 포트로 뜬다
    assert COMMON[("backend", "port")][1] == httpd.PORT == 8000
    assert COMMON[("backend", "healthz")][1] == httpd.HEALTHZ == "/healthz"


def test_포트를_못_잡으면_알리고_올린다_먼저_뜬_것은_멀쩡하다(bundle):
    """8000 을 쥔 것은 대개 이미 도는 다른 백엔드다. 그 위에 하나 더 띄우지 않는다."""
    lines = []

    async def run():
        first = await httpd.start(bundle, port=0, log=lines.append)
        port = first.addresses[0][1]
        try:
            with pytest.raises(OSError):
                await httpd.start(bundle, port=port, log=lines.append)
            async with ClientSession() as session:  # 먼저 뜬 것은 그대로 답한다
                async with session.get(f"http://127.0.0.1:{port}/healthz") as r:
                    return r.status
        finally:
            await first.cleanup()

    assert asyncio.run(run()) == 200
    assert [line for line in lines if "못 잡았다" in line]


@pytest.mark.parametrize("bad", [70000, 999999999, -1, "8000", None, True])
def test_포트가_이상하면_알리고_기본값으로_돈다(bad):
    """설정 검사가 최솟값만 봐서 65535 를 넘는 값이 그대로 온다. 그대로 bind 하면
    OverflowError 로 백엔드가 통째로 안 뜨고 6초마다 다시 뜬다 (healthz 경로와 같은 종류)."""
    lines = []
    assert httpd.http_port(bad, lines.append) == 8000
    assert lines and "기본값으로 돈다" in lines[0]


@pytest.mark.parametrize("good", [0, 1, 8000, 65535])
def test_쓸_수_있는_포트는_그대로_간다(good):
    lines = []
    assert httpd.http_port(good, lines.append) == good  # 0 은 OS 가 빈 포트를 고르는 값이다
    assert lines == []


def test_안내_화면이_단말_번호를_그대로_넣지_않는다(tmp_path):
    """단말 번호는 설정 파일에서 온 글자다. 거르지 않으면 키오스크 안에서 그대로 돈다."""
    async def scenario(get):
        return await get("/")

    (_, _, body), _ = serve(tmp_path / "없는-번들", scenario, device_id="<script>alert(1)</script>")
    assert "<script>alert(1)</script>" not in body
    assert "&lt;script&gt;" in body


def test_index_를_못_읽으면_404_가_아니라_안내_화면이다(bundle, monkeypatch):
    """「있나」를 본 뒤 읽기까지 사이에 파일이 사라질 수 있다(배포가 dist 를 다시 푸는 구간).
    404 로 나가면 키오스크가 크로미움 404 화면에 갇혀 혼자 못 돌아온다.

    ⚠️ 권한(chmod 000)으로는 이 상황을 못 만든다 — CI 는 root 로 돌고 **root 는 그 파일도 읽는다.**
    그래서 읽기 자체에서 예외를 일으킨다. 파일이 사라지는 것과 같은 자리다
    """
    읽기 = Path.read_bytes

    def 읽다_예외가_난다(self, *args, **kwargs):
        if self.name == INDEX_NAME:
            raise OSError("읽는 중에 사라졌다")
        return 읽기(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_bytes", 읽다_예외가_난다)

    async def scenario(get):
        return await get("/")

    (status, kind, body), lines = serve(bundle, scenario)
    assert status == 200
    assert "화면 앱이 아직 없습니다" in body
    assert [line for line in lines if "못 읽었다" in line]


def test_로그에_진짜_잡은_포트를_찍는다(bundle):
    """0 을 주면 OS 가 고른다. 요청한 값을 찍으면 어느 포트를 잡았는지 어디에도 안 남는다."""
    lines = []

    async def run():
        runner = await httpd.start(bundle, port=0, log=lines.append)
        port = runner.addresses[0][1]
        await runner.cleanup()
        return port

    port = asyncio.run(run())
    assert port != 0
    assert f":{port}/" in lines[0] and ":0/" not in lines[0]


# ---- 서버를 내리는 시간 (S15P31E111-163) ----


def stuck_cleanup(cleanup_s):
    """안 끝나는 처리기를 하나 붙여 둔 채 서버를 내린다. 내리는 데 걸린 시간을 준다.

    ⚠️ **aiohttp 기본값은 60초다.** 안 묶으면 붙어 있는 처리기 하나가 거기서 1분을 잡는데,
    단말은 끝내라는 신호 뒤 5초 안에 끝나야 한다 (infra/systemd/e111-backend.service).
    화면 앱의 WebSocket 이 바로 그 「안 끝나는 처리기」다.
    """
    async def run():
        async def never(_request):
            await asyncio.sleep(3600)

        runner = await httpd.start(None, port=0, log=lambda _line: None,
                                   ws=lambda app: app.router.add_get("/never", never),
                                   cleanup_s=cleanup_s)
        port = runner.addresses[0][1]
        async with ClientSession() as session:
            waiting = asyncio.ensure_future(session.get(f"http://127.0.0.1:{port}/never"))
            await asyncio.sleep(0.3)  # 처리기가 서도록
            began = time.monotonic()
            await runner.cleanup()
            took_s = time.monotonic() - began
            waiting.cancel()
            return took_s

    return asyncio.run(run())


def test_cleanup_does_not_wait_out_the_whole_stop_budget():
    assert stuck_cleanup(httpd.CLEANUP_S) < 2.0, "안 끝나는 처리기 하나가 끝내기를 붙잡는다"


def test_the_cleanup_limit_is_the_thing_that_bounds_it():
    """⚠️ 대조군이다. 위가 「원래 빠른 것」인지 「이 값이 묶은 것」인지 가른다."""
    assert stuck_cleanup(2.5) > 2.0  # 늘려 주면 그만큼 기다린다 - 묶는 것이 이 값이 맞다
