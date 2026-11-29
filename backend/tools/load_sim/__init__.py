# backend/tools/load_sim: 가상 단말 N대 부하 도구. 노트북에서 돌린다. 단말에서 돌지 않는다 (S15P31E111-140)
#
#   sim.py    브로커와 단말 N대(control.node)를 띄우고 시나리오를 돌린다      python -m tools.load_sim
#   count.py  출력 폴더의 원본 로그만 읽어 센다. sim.py 가 끝날 때 부른다    python -m tools.load_sim.count <출력 폴더>
#
# control/·contract/ 를 import 해서 쓰기만 한다. 거기 있는 코드를 고치지 않는다.
