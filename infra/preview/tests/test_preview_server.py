# test_preview_server.py: 미리보기 가짜 서버 테스트 (S15P31E111-181)
#
# 돌려 보기
#   .venv/bin/python -m pytest infra/preview -q
#
# 번들은 임시 폴더에 흉내 낸다. 화면 앱 빌드 없이 돈다.

import asyncio
import importlib.util
import json
from pathlib import Path

import pytest
from aiohttp import WSMsgType
from aiohttp.test_utils import TestClient, TestServer

SCRIPT = Path(__file__).resolve().parents[1] / "server.py"
spec = importlib.util.spec_from_file_location("preview_server", SCRIPT)
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


@pytest.fixture
def dist(tmp_path):
    folder = tmp_path / "dist"
    folder.mkdir()
    (folder / "index.html").write_text("<title>V1</title>", encoding="utf-8")
    (folder / "v2.html").write_text("<title>V2</title>", encoding="utf-8")
    (folder / "app.js").write_text("// bundle", encoding="utf-8")
    return folder


def run(dist, scenario):
    async def main():
        client = TestClient(TestServer(server.build_app(dist)))
        await client.start_server()
        try:
            await scenario(client)
        finally:
            await client.close()

    asyncio.run(main())


async def read_until(sock, kind):
    while True:
        body = await asyncio.wait_for(sock.receive_json(), timeout=2)
        if body["type"] == kind:
            return body


def test_root_and_v2_serve_the_bundle(dist):
    async def scenario(client):
        assert "V1" in await (await client.get("/")).text()
        assert "V2" in await (await client.get("/v2.html")).text()
        assert (await client.get("/app.js")).status == 200

    run(dist, scenario)


def test_files_outside_the_bundle_are_not_served(dist):
    (dist.parent / "VERSION").write_text("abc1234", encoding="utf-8")

    async def scenario(client):
        assert (await client.get("/VERSION")).status == 404
        assert (await client.get("/%2e%2e/VERSION")).status in (403, 404)

    run(dist, scenario)


def test_html_is_revalidated_but_bundle_files_are_not_forced(dist):
    async def scenario(client):
        assert (await client.get("/")).headers["Cache-Control"] == "no-cache"
        assert (await client.get("/v2.html")).headers["Cache-Control"] == "no-cache"
        assert (await client.get("/__panel")).headers["Cache-Control"] == "no-cache"
        assert "Cache-Control" not in (await client.get("/app.js")).headers

    run(dist, scenario)


def test_a_new_screen_gets_device_info_first_then_the_current_state(dist):
    async def scenario(client):
        sock = await client.ws_connect("/ws")
        first = await sock.receive_json()
        assert first["type"] == "device.info"
        assert first["v"] == server.V
        assert first["payload"]["role"] == "participant"
        floor = await read_until(sock, "floor.state.participant")
        assert floor["payload"]["status"] == "idle"
        await sock.close()

    run(dist, scenario)


def test_changing_state_reaches_every_screen(dist):
    async def scenario(client):
        one = await client.ws_connect("/ws")
        two = await client.ws_connect("/ws")
        await read_until(one, "connection.status")
        await read_until(two, "connection.status")
        response = await client.post("/__state", params={"name": "진행자 대기열 2명"})
        assert response.status == 200
        for sock in (one, two):
            floor = await read_until(sock, "floor.state.moderator")
            assert [entry["deviceNo"] for entry in floor["payload"]["queue"]] == ["ssafy-02", "ssafy-03"]
        await one.close()
        await two.close()

    run(dist, scenario)


def test_a_screen_connecting_later_gets_the_state_already_chosen(dist):
    async def scenario(client):
        await client.post("/__state", params={"name": "참여자 연결 끊김"})
        sock = await client.ws_connect("/ws")
        status = await read_until(sock, "connection.status")
        assert status["payload"]["status"] == "lost"
        await sock.close()

    run(dist, scenario)


def test_unknown_state_is_refused_and_changes_nothing(dist):
    async def scenario(client):
        assert (await client.post("/__state", params={"name": "없는 상태"})).status == 404
        assert (await client.post("/__state")).status == 404
        names = await (await client.get("/__names")).json()
        assert names["current"] == server.FIRST_STATE

    run(dist, scenario)


def test_a_plain_get_cannot_change_state(dist):
    async def scenario(client):
        # POST 만 받는다. GET 은 정적 파일 라우트로 넘어가 404 가 된다
        assert (await client.get("/__state", params={"name": "참여자 요청 중"})).status == 404
        names = await (await client.get("/__names")).json()
        assert names["current"] == server.FIRST_STATE

    run(dist, scenario)


def test_broken_or_unknown_commands_keep_the_screen_connected(dist):
    async def scenario(client):
        sock = await client.ws_connect("/ws")
        await read_until(sock, "connection.status")
        await sock.send_str("이건 JSON 이 아니다")
        await sock.send_str(json.dumps({"type": "floor.cancel", "v": 3, "cmd_id": "c-1"}))
        await client.post("/__state", params={"name": "참여자 요청 중"})
        floor = await read_until(sock, "floor.state.participant")
        assert floor["payload"]["status"] == "requesting"
        await sock.close()

    run(dist, scenario)


def test_an_oversized_message_closes_only_that_screen(dist):
    async def scenario(client):
        big = await client.ws_connect("/ws")
        other = await client.ws_connect("/ws")
        await read_until(big, "connection.status")
        await read_until(other, "connection.status")
        await big.send_str("x" * (server.MAX_MESSAGE_BYTES + 1))
        msg = await asyncio.wait_for(big.receive(), timeout=2)
        assert msg.type in (WSMsgType.CLOSE, WSMsgType.CLOSING, WSMsgType.CLOSED)
        await client.post("/__state", params={"name": "참여자 요청 중"})
        floor = await read_until(other, "floor.state.participant")
        assert floor["payload"]["status"] == "requesting"
        await other.close()

    run(dist, scenario)


def test_a_screen_that_left_does_not_stop_the_others(dist):
    async def scenario(client):
        gone = await client.ws_connect("/ws")
        stays = await client.ws_connect("/ws")
        await read_until(gone, "connection.status")
        await read_until(stays, "connection.status")
        await gone.close()
        assert (await client.post("/__state", params={"name": "참여자 요청 중"})).status == 200
        floor = await read_until(stays, "floor.state.participant")
        assert floor["payload"]["status"] == "requesting"
        await stays.close()

    run(dist, scenario)


def test_elapsed_time_is_sent_only_while_the_session_runs():
    def floor_of(name):
        return next(e for e in server.STATES[name] if e["type"] == "floor.state.moderator")["payload"]

    assert "sessionElapsedSec" not in floor_of("진행자 세션 전")
    assert floor_of("진행자 세션 중")["sessionElapsedSec"] == 134


def test_utterances_are_numbered_when_sent(dist):
    async def scenario(client):
        sock = await client.ws_connect("/ws")
        await read_until(sock, "connection.status")
        await client.post("/__state", params={"name": "참여자 수신 중"})
        first = await read_until(sock, "utterance")
        await client.post("/__state", params={"name": "진행자 참여자 수신"})
        second = await read_until(sock, "utterance")
        assert second["payload"]["seq"] == first["payload"]["seq"] + 1
        assert "fromRole" not in first["payload"]  # 참여자 단말은 남의 역할을 모른다
        assert second["payload"]["fromRole"] == "participant"
        await sock.close()

    run(dist, scenario)


def test_panel_says_the_data_is_fake_and_shows_the_deployed_commit(dist):
    (dist.parent / "VERSION").write_text("abc1234\n", encoding="utf-8")

    async def scenario(client):
        page = await (await client.get("/__panel")).text()
        assert "가짜" in page
        assert "develop abc1234" in page

    run(dist, scenario)


def test_panel_draws_at_800x480_and_states_that_condition(dist):
    async def scenario(client):
        page = await (await client.get("/__panel")).text()
        assert "width: 800px; height: 480px" in page
        assert "scale(.6, .6667)" in page
        assert "width: 480px; height: 320px" in page
        assert "Pi 에서 직접 재지 않았습니다" in page

    run(dist, scenario)


def test_panel_works_without_a_version_file(dist):
    async def scenario(client):
        response = await client.get("/__panel")
        assert response.status == 200
        assert "커밋 모름" in await response.text()

    run(dist, scenario)


def test_mic_fault_states_send_the_speech_start_before_its_device_fault_end():
    # 화면은 lastEndReason 이 device_fault 로 바뀌는 순간과 그 직전 발언자로 안내한다 (sessionStore faultEnded).
    # 발언 시작 없이 끝만 보내면 화면이 누구 발언인지 몰라 안내하지 않는다
    def floors_of(name, kind):
        return [e["payload"] for e in server.STATES[name] if e["type"] == kind]

    participant = floors_of("참여자 마이크 실패", "floor.state.participant")
    assert participant[0]["status"] == "speaking"
    assert participant[0]["currentSpeaker"] == {"deviceNo": server.PARTICIPANT_NO}
    assert "lastEndReason" not in participant[0]
    assert participant[-1]["currentSpeaker"] is None
    assert participant[-1]["lastEndReason"] == "device_fault"

    moderator = floors_of("진행자 참여자 마이크 실패", "floor.state.moderator")
    assert moderator[0]["currentSpeaker"] == {"deviceNo": server.PARTICIPANT_NO, "role": "participant"}
    assert "lastEndReason" not in moderator[0]
    assert moderator[-1]["currentSpeaker"] is None
    assert moderator[-1]["lastEndReason"] == "device_fault"


def test_there_are_thirteen_states_and_the_first_one_exists():
    assert len(server.STATES) == 13
    assert server.FIRST_STATE in server.STATES
