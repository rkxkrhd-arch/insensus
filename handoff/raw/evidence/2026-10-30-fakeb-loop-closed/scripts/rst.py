# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# rst.py: 안 읽은 데이터를 둔 채 close() 하면 리눅스는 FIN 대신 RST 를 보낸다. 받는 쪽이 마지막 바이트를 읽을 수 있나?
# 서버 = 브로커 자리, 클라이언트 = 단말 자리. 클라이언트는 "BYE"(DISCONNECT 자리)를 보내고 바로 닫는다.
import socket, threading, time

def trial(client_reads_first, server_writes_after):
    srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1)
    cli = socket.create_connection(srv.getsockname()); conn, _ = srv.accept()
    conn.sendall(b"x" * 4096)            # 브로커가 보낸 PUBLISH (단말이 아직 안 읽음)
    time.sleep(0.05)
    if client_reads_first:
        cli.recv(65536)                  # 다 읽고 닫으면 FIN
    cli.sendall(b"BYE"); cli.close()     # DISCONNECT 를 보내고 닫는다
    time.sleep(0.05)
    result = []
    if server_writes_after:              # 브로커가 읽기 전에 쓰기부터 한다(보낼 PUBLISH 가 더 있다)
        try:
            conn.send(b"y" * 100); result.append("write ok")
        except OSError as e:
            result.append(f"write {type(e).__name__}")
    try:
        result.append(f"read {conn.recv(100)!r}")
    except OSError as e:
        result.append(f"read {type(e).__name__}")
    conn.close(); srv.close()
    return " → ".join(result)

for reads in (True, False):
    for writes in (False, True):
        print(f"단말이 {'다 읽고' if reads else '안 읽은 채'} 닫음, 브로커가 {'쓰기 먼저' if writes else '바로 읽기'}: {trial(reads, writes)}")
