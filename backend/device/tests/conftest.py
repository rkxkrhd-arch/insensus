# backend/ 를 import 경로에 넣는다. 그래야 device.audio_in 으로 부를 수 있고,
# backend-split.md §8 의 경계 검사(device 안에서 control 을 import 했는가)와 모양이 맞는다.
#
# ⚠️ 패키지 배치(__init__.py 를 어디까지 두는가, 어디를 sys.path 에 넣는가)는 A-11 단말 안 뼈대가
# 생기면 둘이 맞춰야 할 수 있다. 지금은 device/ 안에서만 쓰는 최소한으로 둔다.

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
