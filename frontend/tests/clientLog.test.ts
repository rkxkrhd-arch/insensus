// 돌려 보기: cd frontend && npm test
// 시험 도구를 더 깔지 않는다. Node 내장 러너와 타입 지우기로 돈다 (Node 24).
import assert from "node:assert/strict";
import { test } from "node:test";

import { createClientLog, FLUSH_COUNT, KEEP_MAX } from "../src/net/clientLog.ts";

function rig(open = true) {
  const sent: { entries: Record<string, unknown>[]; dropped?: number }[] = [];
  const timers: (() => void)[] = [];
  let time = 1000;
  const state = { open };
  const log = createClientLog(
    (body) => {
      if (!state.open) return false;
      const parsed = JSON.parse(body);
      assert.equal(parsed.type, "client.log");
      assert.equal(parsed.v, 3);
      assert.equal(parsed.cmd_id, undefined); // 명령이 아니다. 계약의 cmd_id 를 안 쓴다
      sent.push(parsed.payload);
      return true;
    },
    {
      now: () => time,
      schedule: (fn) => {
        timers.push(fn);
        return timers.length;
      },
      cancel: (id) => {
        timers[id - 1] = () => {};
      },
    },
  );
  return {
    log,
    sent,
    state,
    fire: () => timers.splice(0).forEach((fn) => fn()),
    pending: () => timers.length,
    tick: (ms: number) => {
      time += ms;
    },
  };
}

const moderator = (session: string, speaker: string | null, turn: number, silenceSec?: number) =>
  ({
    type: "floor.state.moderator",
    payload: {
      session,
      currentSpeaker: speaker ? { deviceNo: speaker, role: "participant", silenceSec } : null,
      turn,
      queue: [],
      devices: [],
    },
  }) as never;

test("명령은 cmd_id 와 대상을 시각과 함께 남긴다", () => {
  const r = rig();
  r.log.cmd("c-7", "floor.grant", "ssafy-02");
  r.log.flush();
  assert.deepEqual(r.sent[0].entries, [{ ev: "cmd", t_ms: 1000, cmd_id: "c-7", type: "floor.grant", device: "ssafy-02" }]);
});

test("연결과 끊김을 시도 횟수와 함께 남긴다", () => {
  const r = rig();
  r.log.ws("open", 0);
  r.log.ws("close", 2);
  r.log.flush();
  assert.deepEqual(r.sent[0].entries, [
    { ev: "ws", t_ms: 1000, what: "open", attempt: 0 },
    { ev: "ws", t_ms: 1000, what: "close", attempt: 2 },
  ]);
});

test("같은 발언권 상태는 한 번만 남긴다. 1초 주기 전송이 줄을 채우지 않게", () => {
  const r = rig();
  r.log.received(moderator("running", "ssafy-02", 3, 1));
  r.log.received(moderator("running", "ssafy-02", 3, 2)); // 무음 경과만 바뀌었다
  r.log.received(moderator("running", null, 3));
  r.log.flush();
  assert.deepEqual(
    r.sent[0].entries.map((x) => x.speaker ?? null),
    ["ssafy-02", null],
  );
});

test("다시 붙으면 같은 상태도 다시 남긴다. 다시 받은 것을 보이게", () => {
  const r = rig();
  r.log.received(moderator("running", null, 3));
  r.log.ws("open", 0);
  r.log.received(moderator("running", null, 3));
  r.log.flush();
  assert.equal(r.sent[0].entries.filter((x) => x.ev === "state").length, 2);
});

test("자막은 번호와 보낸 단말만 남기고 원문은 안 남긴다", () => {
  const r = rig();
  r.log.received({
    type: "utterance",
    payload: { seq: 4, fromDeviceNo: "ssafy-03", srcLang: "ko", original: "안전모를 쓰세요" },
  } as never);
  r.log.received({
    type: "floor.state.participant",
    payload: { status: "speaking", currentSpeaker: null, recognizedText: "안전모를 쓰세요" },
  } as never);
  r.log.flush();
  const body = JSON.stringify(r.sent);
  assert.ok(!body.includes("안전모"), body);
  assert.deepEqual(r.sent[0].entries[0], { ev: "state", t_ms: 1000, type: "utterance", seq: 4, from_device: "ssafy-03" });
});

test("거부는 cmd_id 와 사유를 남긴다", () => {
  const r = rig();
  r.log.received({ type: "command.rejected", payload: { cmd_id: "c-7", reason: "not_in_queue", deviceNo: "ssafy-02" } } as never);
  r.log.flush();
  assert.deepEqual(r.sent[0].entries[0], {
    ev: "state",
    t_ms: 1000,
    type: "command.rejected",
    cmd_id: "c-7",
    reason: "not_in_queue",
    device: "ssafy-02",
  });
});

test("세션은 시작·끝과 ID 를 남긴다", () => {
  const r = rig();
  r.log.received({ type: "session", payload: { state: "started", sessionId: "s-1" } } as never);
  r.log.flush();
  assert.deepEqual(r.sent[0].entries[0], { ev: "state", t_ms: 1000, type: "session", what: "started", session_id: "s-1" });
});

test("1초 타이머로 묶어 보낸다. 줄마다 보내지 않는다", () => {
  const r = rig();
  r.log.ws("open", 0);
  r.log.ws("close", 1);
  assert.equal(r.sent.length, 0);
  assert.equal(r.pending(), 1, "타이머는 하나다");
  r.fire();
  assert.equal(r.sent.length, 1);
  assert.equal(r.sent[0].entries.length, 2);
});

test("많이 쌓이면 타이머를 안 기다린다", () => {
  const r = rig();
  for (let i = 0; i < FLUSH_COUNT; i += 1) r.log.ws("open", i);
  assert.equal(r.sent.length, 1);
  assert.equal(r.sent[0].entries.length, FLUSH_COUNT);
});

test("끊긴 동안은 들고 있다가 다시 붙으면 보낸다", () => {
  const r = rig(false);
  r.log.ws("close", 1);
  r.fire();
  assert.equal(r.sent.length, 0);
  r.state.open = true;
  r.fire();
  assert.equal(r.sent.length, 1, "못 보냈으면 타이머를 다시 건다");
  assert.equal(r.sent[0].entries.length, 1);
});

test("한도를 넘으면 오래된 것부터 버리고 버린 수를 알린다", () => {
  const r = rig(false);
  for (let i = 0; i < KEEP_MAX + 5; i += 1) r.log.ws("close", i);
  r.state.open = true;
  r.log.flush();
  assert.equal(r.sent[0].entries.length, KEEP_MAX);
  assert.equal(r.sent[0].entries[0].attempt, 5);
  assert.equal(r.sent[0].dropped, 5);
});

test("보내다 터져도 부르는 쪽으로 안 올라간다", () => {
  const log = createClientLog(
    () => {
      throw new Error("소켓이 닫혔다");
    },
    { now: () => 1, schedule: () => 1, cancel: () => {} },
  );
  log.ws("open", 0);
  assert.doesNotThrow(() => log.flush());
});

test("모양을 모르는 메시지도 안 터진다", () => {
  const r = rig();
  r.log.received({ type: "새 이름" } as never);
  r.log.received({ type: "floor.state.moderator" } as never);
  r.log.received({ type: "utterance", payload: null } as never);
  r.log.flush();
  assert.deepEqual(
    r.sent[0].entries.map((x) => x.type),
    ["새 이름", "floor.state.moderator", "utterance"],
  );
});

test("닫으면 남은 것을 보내고 타이머를 치운다", () => {
  const r = rig();
  r.log.ws("close", 1);
  r.log.close();
  assert.equal(r.sent.length, 1);
  r.fire();
  assert.equal(r.sent.length, 1);
  r.log.ws("open", 0);
  assert.equal(r.pending(), 0, "닫은 뒤에는 쌓지 않는다");
});
