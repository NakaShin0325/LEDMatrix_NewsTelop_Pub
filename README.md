# LEDマトリックスニューステロップ

<img src="./Movie_Photo/正面.jpg" width = "500">
<img src="./Movie_Photo/裏面.jpg" width = "300">

[動作動画](./Movie_Photo/動作風景.mp4)

本システムは、Raspberry Pi 5と、HUB75で接続するLEDドットマトリックスでRSSを昔の新幹線のニューステロップ風に表示する
また、赤外線リモコンの入力により、各記事をブックマークし、後に他のデバイスから元記事を確認できるようにする

## 特徴
- RSSを定期取得し、各フィードエントリーのタイトルをスクロール表示
- 赤外線リモコンでの入力を受付し、以下の動作を行う
    - 点灯/消灯
    - 各記事のスクロールを先頭に戻す
    - 記事のスキップ
    - 記事のブックマーク：SQLite3DB
- スマートスピーカーとスマートリモコンの組み合わせにより、上記は音声操作も可能
- TailscaleのVPN内でFlaskサーバーを公開し、外出先でもVPN参加によってブックマークした記事をブラウザ参照可能

<img src="./Movie_Photo/BookmarkView.png" height = "250">

## 作成理由
- 素人がDXで使いそうな技術を一通り広く浅く学びたかったため
    - Linux
    - python
    - Git
    - システム設計図
    - データベース
    - VPN接続
        など
- 情報収集でスマホに依存しすぎないため

## システム構成
![System Diagram](./SystemDiagram/SystemDiagram.png)

## 使用デバイス
主要な部品として以下を使用
|種別|品番|数量|
|---|---|---|
|制御PC|Raspberry Pi5|1|
|64×32LEDマトリックスパネル|[WAVESHARE-20117](https://www.switch-science.com/products/7553)|3|
|赤外線リモコン受信モジュール|[SSCI-098908](https://www.switch-science.com/products/9890)|1|
|Raspberry Pi用ユニバーサル基板|[AE-RasPi-Universal 111073](https://akizukidenshi.com/catalog/g/g111073/)|1|
|赤外線リモコン|[ニトリCIO1/2/3用](https://www.nitori-net.jp/ec/product/2113400003101/?srsltid=AY6E961t_BhqZMhmuA-yIlPdWtiaNPxiy3XpKn04uV_Qn1morTs4eQpJ)|1|
|スマートリモコン|[TP-link Tapo H110](https://www.tp-link.com/jp/smart-home/tapo/tapo-h110/)|1|
|スマートスピーカー|Alexa Echo Dot|1|
LEDマトリックスは3枚を横に連結し、32行192列とした。
電源は5V2AのAC/DCアダプターを使用しており、現時点本プロジェクトでは十分な容量であることを実測より確認しているが、全てのLEDを最大輝度で光らせる等すると不足する可能性があるため、注意する。

## 配線
ディスプレイ配線は[rpi-rgb-led-matrix wiring.md](https://github.com/hzeller/rpi-rgb-led-matrix/blob/master/wiring.md)の[1]を基に配線

これに加えて、赤外線受信モジュールを配線。IOピンはGPIO3へ今回配置（後述のlirc立ち上げに関係）

[RaspPi用ユニバーサル基板実装時の配線図](./WiringDiagram/WiringDiagram_on_board.png)

## 実行環境
以下の環境で動作を確認
|項目|バージョン・環境|
|---|---|
|ハードウェア|Raspberry Pi 5|
|OS|Debian GNU/Linux 13 (trixie)|
|Linuxカーネル|6.18.60+rpt-rpi-2712|
|Python|3.13.5|


## Python実行環境構築
開発中は試行錯誤しながら環境構築を行ったため、本項では開発完了後に整理した推奨手順を記載する。実際の開発環境とは一部手順が異なるため、記載どおりに構築できない可能性がある点に留意されたい。
### Python仮想環境の立ち上げ
一部のライブラリはAPTでは提供されていないため、pipによるインストールが必要となる。
Debian系OSではPEP 668によりシステム環境へのpipインストールが制限されているため、仮想環境を使用することを推奨する。

```bash
sudo apt install python3-venv
python3 -m venv venv #仮想環境の生成
source venv/bin/activate #仮想環境の有効化
```

以降のpipによるインストール及びpythonの実行は仮想環境内で実施する。

なお、開発時には `--break-system-packages` を使用してシステム環境にインストールしてしまったが、
環境管理上の問題が発生する可能性があるため推奨しない。

### rpi-rgb-led-matrixのインストール
C++で実装されたライブラリをPythonから利用するため、Pythonバインディングをインストールする。
```bash
sudo apt-get install python-dev-is-python3 python3-pil cython3
pip install Pillow
pip install git+https://github.com/hzeller/rpi-rgb-led-matrix
```

### その他Pythonライブラリのインストール
以下のPythonライブラリをインストールする
```bash
pip install requests feedparser Flask
```

## 赤外線リモコンのセットアップ
2026/11/28現在、特定のリモコン（ニトリのLED照明CIO1/2/3用）にしか対応していない
同じフォーマットの信号であれば他に使えるリモコンもあるだろうが、一般的なフォーマットではなさそうなので対応機種は少なさそう
赤外線リモコン操作をせず、記事を流すだけなら無視して良い

### 信号受信準備
PythonライブラリのgpiozeroでGPIOピンに入力された信号解析しようとしても、信号周期に対して動作が遅すぎて解析が間に合わない
irrpがpythonのIR信号解析ライブラリとしては情報が多そうだが、Raspberry Pi 4までしか対応しておらず、手持ちのRaspberry Pi 5では動作しない（依存関係のpigpioが対応していない）
そこで、Linuxのパッケージであるlircを使用する。
```bash
nano /boot/firmware/config.txt
```
以下をファイル末尾に追記する。
```INI
dtoverlay=gpio-ir,gpio_pin=3 
```
なお、※一般的にはpin=17だが、ディスプレイが該当ピン占有のため今回はGPIO3を使用。赤外線受信モジュールのIOピン接続先に合わせて適宜変更する。

その後、必要なパッケージをインストール
```bash
sudo apt update
sudo apt install lirc
sudo apt install v4l-utils
sudo reboot
```
再起動後、以下で/dev/lirc0の存在を確認。環境次第ではlirc1になることもあるため、その場合は後のコマンドを修正。
```bash
ls /dev/lirc*
```

### 信号解析
CIO1/2/3と同じフォーマットのリモコンを使う場合は以下入力後、リモコンのボタンを押すとバイト列で信号が出力されるので、出力に合わせてmain.pyのBUTTONを書き換える。
```bash
ir-ctl -r -d /dev/lirc0 | python decoder.py
```
出力例：0x13

異なる信号フォーマットの場合には、以下コマンド入力後に使用するリモコンのボタンを1度押す
```bash
ir-ctl -r -d /dev/lirc0
```
すると、次のように信号のON/OFFの時間がμ秒単位で+/-表示で出力される
+3129 -1402 +469 -1060 +469 -294 ...
これを解析して、信号フォーマットに合わせたデコーダーとなる関数を作成、各ボタンの解析をすすめる。
その後main.pyのBUTTONのバイト列とir_receiver.pyのdecode関数も修正する

## その他設定
使用環境、好みでmain.pyの各変数を設定
DISPLAY_WIDTHやRSS_URL_LISTなど
(DISPLAY_HEIGHTも一応あるが、32行ディスプレイしか想定していない)
AlexaとTAPOスマートリモコンの設定はそれぞれの公式アプリでリモコン登録を行うだけであり、割愛

## 使い方
仮想環境を有効化した状態でmain.pyを実行
```bash
source venv/bin/activate #既に有効化していれば不要
python main.py&
```
バックグラウンド実行でなくて良ければ、＆を省略する
なお、sudoを付けないとrpi-rgb-led-matrixはうまく動作しないと記載されているドキュメントも見つかるが、当方の環境ではsudoで実行すると赤外線リモコン受信ができなくなったため、sudo無しで動かしている。
必要に応じてsudoで実行すること。（その際、赤外線受信ができるかは不明）

SSH接続からの実行であれば、切断後も稼働するようにnohupで実行。末尾に&を入れることでバックグラウンド実行になる。
```bash
source venv/bin/activate #既に有効化していれば不要
nohup python main.py&
```
ブックマークをTailscale参加端末から見たい場合は、Raspberry PiをTailscaleに参加させた上で、server.pyも実行しておく
```bash
nohup python server.py&
```

終了するときは、プロセスIDを調べてkillすればよい
```bash
ps aux | grep "main.py" #プロセスIDを確認する 
sudo kill [プロセスID]
```

##参考情報
rpi-rgb-led-matrixの扱いに関しては配布元の他、以下を参考にして開発をスタートしております

[HUB75をRaspberryPiで制御して新幹線車内の電光掲示板っぽいのを作る](https://qiita.com/Sand-River/items/eb4e4a3cce519fb8db50)

## 今後
コンテンツ種類追加
    天気や為替の表示
    クイズとか？（英語の問題とその回答のセットとか）
        結局今の電車っぽい（埼京線とか）
    GPT-APIなどの連携で指示した記事の要約文作成及び表示とか
        元々やろうとして劣後にしていたが実装すべきかどうか
            ランニングコストがかかる
            RSSの記事本文でそれなりの情報量があり、これ以上の長文情報をこのディスプレイで写しても読みにくいかも
            bookmark機能で十分
            AIに記事本文を読めなくさせているケースがある（Yahoo）
            といって、Pythonのスクレイピングは各サイト毎の構造に合わせてスクリプト修正が必要なのでそこまではしたくない
リファクタリングも随時
赤外線リモコン動作関係をもう少し汎用的なスクリプトにする


## License

This project is licensed under the **GNU General Public License v3.0 or later (GPL-3.0-or-later)**.

See [LICENSE](./LICENSE) for the full license text.

### Third-party libraries

This project uses the following open-source libraries:

| Library | License |
|---|---|
| [rpi-rgb-led-matrix](https://github.com/hzeller/rpi-rgb-led-matrix) | GPL-2.0-or-later |
| [Requests](https://github.com/psf/requests) | Apache-2.0 |
| [feedparser](https://github.com/kurtmckee/feedparser) | BSD-2-Clause |
| [Pillow](https://github.com/python-pillow/Pillow) | HPND |
| [Flask](https://github.com/pallets/flask) | BSD-3-Clause |

Third-party libraries retain their respective copyrights and licenses.

### Fonts

This project includes the following fonts:

| Font | Author / Copyright | Source |
|---|---|---|
| JF-Dot-jiskan16.ttf | JEITA and respective copyright holders | [JF Dot Font](http://jikasei.me/font/jf-dotfont/) |
| misaki_gothic_2nd.ttf | Copyright (C) 2002-2021 Num Kadoma | [Little Limit](https://littlelimit.net/misaki.htm) |

The fonts are third-party materials and are not covered by this project's GPL license.

Please refer to the original font authors' license terms.

For further information, see [LICENSES.md](./LICENSES.md).