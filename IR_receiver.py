# Copyright (C) 2026 NakaShin0325
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
# See the GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.

#赤外線リモコンの信号解析
#LED天井灯（ニトリCIO1)のリモコンCH2で作成。異なるリモコンの場合、decode()とBUTTONSは別途用意が必要。
#信号解析の際は、ir-ctl -r -d /dev/lirc0 | python decoder.py　にてコマンドラインから起動し、バイト列取得
#赤外線レシーバはVishay社のTSSP4038を使用（実際はスイッチサイエンスの赤外線リモコンモジュール)

import queue
import re
import subprocess
import threading
import time

TH = 650
DEDUP_SEC = 0.3

#デコードした信号と信号名のペア。リモコンの種別ごとに、解析し、書き換えが必要
BUTTONS = {
    bytes([0x13, 0x17, 0x10]): "電源",
    bytes([0x13, 0x17, 0x12]): "全灯",
    bytes([0x13, 0x17, 0x11]): "暗い",
    bytes([0x13, 0x17, 0x14]): "明るい",
    bytes([0x13, 0x17, 0x13]): "白色",
    bytes([0x13, 0x17, 0x15]): "暖色",
}
button_queue = queue.Queue()

def decode(vals, th=TH):
    #LED天井灯（ニトリCIO1)のリモコンCH2で作成。生データ例は末尾記載
    i = next((k for k, v in enumerate(vals) if v > 2000), None)
    if i is None:
        return None
    seq = vals[i + 2:]
    bits = []
    for k in range(0, len(seq) - 1, 2):
        space = -seq[k + 1]
        if space > 5000:
            break
        bits.append(1 if space > th else 0)
    if len(bits) < 8:
        return None
    return bytes(
        sum(b << n for n, b in enumerate(bits[k:k + 8]))
        for k in range(0, len(bits) - 7, 8)
    )

    #適合する生データ例
    #+3128 -1401 +499 -1029 +495 -1034 +495 -269 +495 -269 +495 -1033 +495 -269 +494 -269 +495 -269 +495 -1033 +495 -1033 +495 -1033 +495 -269 +495 -1037 +491 -269 +495 -269 +496 -267 +495 -269 +495 -268 +495 -269 +495 -269 +495 -1033 +495 -269 +495 -269 +495 -269 +495 -9777 +3134 -1401 +495 -1033 +495 -1033 +495 -269 +495 -269 +495 -1034 +495 -269 +495 -269 +495 -273 +495 -1029 +495 -1034 +495 -1033 +495 -269 +495 -1034 +495 -269 +495 -269 +495 -269 +495 -269 +495 -269 +499 -265 +495 -273 +495 -1029 +495 -269 +499 -269 +495 -269 +495 -9774 +3134 -1401 +499 -1029 +499 -1029 +495 -273 +495 -269 +495 -1029 +499 -269 +495 -269 +495 -269 +495 -1029 +499 -1032 +493 -1033 +494 -269 +495 -1034 +495 -269 +494 -269 +495 -269 +495 -269 +495 -269 +495 -273 +495 -269 +470 -1054 +498 -269 +470 -294 +470 -293 +469 -18845


def ir_worker():
    #ir-ctlをサブプロセスで実行し、受信した信号を基にリモコンボタン名のQueを追加する
    cmd = ["stdbuf", "-oL", "ir-ctl", "-r", "-d", "/dev/lirc0"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)
    last_code, last_time = None, 0.0
    for line in proc.stdout:
        vals = [int(x) for x in re.findall(r"[+-]\d+", line)]
        if not vals:
            continue
        code = decode(vals)
        if code is None:
            continue
        now = time.monotonic()
        #同じコードが短期間に連続してきた場合に無視
        if code == last_code and now - last_time < DEDUP_SEC:
            continue
        last_code, last_time = code, now
        name = BUTTONS.get(code)
        if name:
            button_queue.put(name)

def start_ir():
    t = threading.Thread(target=ir_worker, daemon=True)
    t.start()