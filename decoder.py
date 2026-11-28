#赤外線リモコンの信号解析
#ニトリCIO1/2/3（天井灯）のリモコン信号を基に作成
#異なるリモコンの場合恐らくスクリプトは書き直しが必要
#信号解析の際は、ir-ctl -r -d /dev/lirc0 | python decoder.py　にてコマンドラインから起動し、バイト列取得
#赤外線レシーバはVishay社のTSSP4038を使用（実際はスイッチサイエンスの赤外線リモコンモジュール)

import re
import sys


def decode(text, th=650):
    vals = [int(x) for x in re.findall(r'[+-]\d+',text)]
    i = next(k for k, v in enumerate(vals) if v > 2000)   # リーダーの位置
    seq = vals[i + 2:]                                    # リーダー2要素を飛ばす
    bits = []
    for k in range(0, len(seq) - 1, 2):
        space = -seq[k + 1]
        if space > 5000:                                  # ストップビット以降は無視
            break
        bits.append(1 if space > th else 0)
    return bytes(
        sum(b << n for n, b in enumerate(bits[k:k + 8]))
        for k in range(0, len(bits) - 7, 8)
    )

#確認したボタンのバイト列のリスト
#ニトリCIO1/2/3 CH2
#BUTTONS = {
#    bytes([0x13, 0x17, 0x10]): "電源",
#    bytes([0x13, 0x17, 0x12]): "全灯",
#    bytes([0x13, 0x17, 0x11]): "暗い",
#    bytes([0x13, 0x17, 0x14]): "明るい",
#    bytes([0x13, 0x17, 0x13]): "白色",
#    bytes([0x13, 0x17, 0x15]): "暖色",
#}

#コマンドライン実行用　デコードしたバイト列を返す
def main():
    text = sys.stdin.readline()
    print(decode(text))

if __name__ == '__main__':
    main()

