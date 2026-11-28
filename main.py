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

import csv
import time
from datetime import datetime,timezone,timedelta
import calendar
import sys
import IR_receiver as ir
import queue
import requests
import feedparser

import sqlite3

from rgbmatrix import RGBMatrix, RGBMatrixOptions
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

font8_path = Path(__file__).parent / "fonts" / "misaki_gothic_2nd.ttf"
font16_path = Path(__file__).parent / "fonts" / "JF-Dot-jiskan16.ttf"
font8= ImageFont.truetype(str(font8_path), 8)
font16 = ImageFont.truetype(str(font16_path), 16)

DISPLAY_HEIGHT = 32
DISPLAY_WIDTH = 192

UPDATE_FREQ = 14400 #RSS更新頻度(秒)
OLD_DAY = 1 #n日前のpubDateの記事を除外
SCROLL_INTV = 0.03 #スクロール速度(低いほど速)

#使用するRSSのURLをリスト化
SAITAMA = "https://news.yahoo.co.jp/rss/media/saitama/all.xml"
GIGAZINE = "https://gigazine.net/news/rss_2.0/"
SANKEI = "https://assets.wor.jp/rss/rdf/sankei/flash.rdf"
NIKKEI = "https://assets.wor.jp/rss/rdf/nikkei/news.rdf"
NHK_MAIN = "https://news.web.nhk/n-data/conf/na/rss/cat0.xml" #NHK主要
NHK_SO = "https://news.web.nhk/n-data/conf/na/rss/cat1.xml" #NHK社会
NHK_EN = "https://news.web.nhk/n-data/conf/na/rss/cat2.xml" #NHK文化・エンタメ
NHK_SC = "https://news.web.nhk/n-data/conf/na/rss/cat3.xml" #NHK科学・医療
NHK_PO = "https://news.web.nhk/n-data/conf/na/rss/cat4.xml" #NHK政治
NHK_EC = "https://news.web.nhk/n-data/conf/na/rss/cat5.xml" #NHK経済
NHK_IN = "https://news.web.nhk/n-data/conf/na/rss/cat6.xml" #NHK国際

RSS_URL_LIST =[
    NHK_SO,
    NHK_EN,
    NHK_SC,
    NHK_PO,
    NHK_EC,
    NHK_IN,
    SAITAMA,
    GIGAZINE]

BOOKMARKDB = Path(__file__).parent /"bookmark.sqlite3"

def main():
    try:
        matrix = get_matrix()
        RSS_data = []
        RSS_images = []
        last_execution = 0

        ir.start_ir()

        print("Press CTRL-C to stop.")        
        
        while True:
            #update_freqの頻度でRSS_imageを更新
            current_time = time.time()
            if current_time - last_execution >= UPDATE_FREQ:
                RSS_data.clear()
                RSS_images.clear()
                #RSSをURLから取得し、チャンネル毎に記事の選別と修正を行い、RSS_dataへ追加
                for RSS_URL in RSS_URL_LIST:
                    contents = get_RSS(RSS_URL)
                    format_RSS_contents(contents,RSS_URL) #RSS_URLはチャンネルの判別キーとして使う
                    RSS_data.append(contents)
                    #if contents is not None:
                        #save_RSS_to_csv(contents, datetime.now().astimezone())
                #各RSSを画像化等を行い、RssImageオブジェクトにする
                for contents in RSS_data:
                    RSS_images.extend(RssImage.create(contents))

                #更新時刻を残し、表示用にイメージ化してもっておく
                last_execution = current_time
                updateMsg1 = "RSS更新時刻　：　"
                updateMsg2 = datetime.fromtimestamp(last_execution).strftime('%Y/%m/%d %H:%M')
                updateMsgImg1 = text_to_image(updateMsg1)
                updateMsgImg2 = text_to_image(updateMsg2)
            
            #更新時刻を描画
            clear_display(matrix)
            matrix.SetImage(updateMsgImg1)
            matrix.SetImage(updateMsgImg2,offset_y=16)
            time.sleep(3)

            #RSS情報のディスプレイ表示
            RSS_display(RSS_images,matrix)

    except KeyboardInterrupt:
        sys.exit(0)

def get_matrix():
    # Configuration for the matrix
    options = RGBMatrixOptions()
    options.rows = DISPLAY_HEIGHT
    options.cols = DISPLAY_WIDTH
    options.chain_length = 1
    options.parallel = 1
    options.hardware_mapping = 'regular'

    options.gpio_slowdown = 5
    options.limit_refresh_rate_hz = 120
    # options.show_refresh_rate = 1
    options.brightness = 50
    options.disable_hardware_pulsing = True

    return RGBMatrix(options = options)

def get_RSS(RSS_URL):
    try:
        # RSSを取得
        response = requests.get(RSS_URL, timeout=10)
        response.raise_for_status()

        # RSSを解析
        contents = feedparser.parse(response.content)

        if contents.bozo:
            print("RSSの解析時に警告が発生しました:",
                  contents.bozo_exception)

        return contents

    except requests.exceptions.RequestException as e:
        print(f"url:{RSS_URL}\nRSSの取得に失敗しました:", e)
        return None

def save_RSS_to_csv(contents, retrieved_at):
    csv_path = Path(__file__).parent / "rss_data.csv"
    fieldnames = ["retrieved_at", "channel_title", "item_title", "item_link"]

    try:
        write_header = not csv_path.exists() or csv_path.stat().st_size == 0
        with csv_path.open("a", newline="", encoding="utf-8") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
            if write_header:
                writer.writeheader()

            channel_title = contents.feed.get("title", "")
            timestamp = retrieved_at.isoformat(timespec="seconds")
            for entry in contents.entries:
                writer.writerow({
                    "retrieved_at": timestamp,
                    "channel_title": channel_title,
                    "item_title": entry.get("title", ""),
                    "item_link": entry.get("link", ""),
                })
    except OSError as e:
        print(f"CSVファイルへの保存に失敗しました ({csv_path}):", e)

def RSSentry_to_SQLite(rssImage):
    if rssImage.channeltext is None or rssImage.itemtext is None:
        return

    conn = sqlite3.connect(BOOKMARKDB)
    cur = conn.cursor()
    data = [
        rssImage.channeltext.get('title'),
        rssImage.itemtext.get('title'),
        rssImage.itemtext.get('link')
    ]
    cur.execute("""INSERT INTO bookmark (channel,title,URL) VALUES(?,?,?)""",data)
    conn.commit()
    conn.close()
    
def clear_display(matrix:RGBMatrix):
    image = Image.new('RGB',(DISPLAY_WIDTH,DISPLAY_HEIGHT),(0,0,0))
    matrix.SetImage(image)

class RssImage:
    def __init__(self, channel, item, channeltext=None, itemtext=None):
        self.channel = channel
        self.item = item
        self.channeltext = channeltext
        self.itemtext = itemtext

    @classmethod
    def create(cls, contents):
        #一つのRSSのデータから、イメージとそのメタデータ及び元データの組を作りRssImageオブジェクトの配列を返す
        if contents is None:
            #RSSデータが空の時の処理
            channelImageMetadata = cls._create_text_image("エラー",font8,(255,0,0),4)
            itemImageMetadata = cls._create_text_image("RSS取得失敗",font16,(255,128,25),0)
            return [cls(channelImageMetadata, itemImageMetadata)]

        rss_images = []
        for index , entry in enumerate(contents.entries):
            #チャンネルタイトルに記事のインデックスを追記
            channel_title = contents.feed.get("title", "不明")
            channel_title += f"({index+1}/{len(contents.entries)})"
            # チャンネルタイトルのイメージ描画
            channelImageMetadata = cls._create_text_image(
            channel_title, font8, (255, 0, 0), 4
            )
            #記事タイトルのイメージ描画
            itemImageMetadata = cls._create_text_image(
                entry.title, font16, (255, 128, 25), 0
            )
            rss_images.append(cls(
                channelImageMetadata,
                itemImageMetadata,
                contents.feed,
                entry
            ))
        return rss_images

    @staticmethod
    def _create_text_image(text, font, color, y):
        # テキストの描画サイズを取得
        bbox = ImageDraw.Draw(
            Image.new('RGB', (1, 1))
        ).textbbox((0, y), text, font=font)

        width = bbox[2]+1 #最後の1ドットは空けないとスクロールがきれいに終わらない
        height = 16

        # 画像を生成して描画
        image = Image.new('RGB', (width, height), (0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.text((0, y), text, fill=color, font=font)

        return {
            'image': image,
            'width': width,
            'height': height
        }
        
def format_RSS_contents(contents,RSS_URL):
    #各RSS毎に特定のルールで文書の整形や記事の選別を行う
    if contents is None:
        return
    
    #pubDateが2日以上前の記事を除外(pubDateの記載がない記事は除外しない)
    threshold = datetime.now(timezone.utc) - timedelta(days=OLD_DAY)

    def is_recent(entry):
        parsed = entry.get("published_parsed")
        if parsed is None:
            return True
        published = datetime.fromtimestamp(calendar.timegm(parsed), tz=timezone.utc)
        return published > threshold

    contents['entries'] = [
        entry for entry in contents['entries'] if is_recent(entry)
    ]

    #ヤフー埼玉新聞RSSの場合の処理
    #記事タイトルもしくはdescriptionに「さいたま」が含まれている記事のみに選別し、タイトル末尾の(埼玉新聞)を削除
    if RSS_URL == SAITAMA:
        contents['entries'] = [
            entry for entry in contents['entries']
            if "さいたま" in entry.get("title", "") or "さいたま" in entry.get("summary","")
        ]
        for entry in contents['entries']:
            entry['title'] = entry['title'].replace('(埼玉新聞)','')
    return

def poll_button():
    try:
        return ir.button_queue.get_nowait()
    except queue.Empty:
        return None

def RSS_display(rss_images:list[RssImage],matrix):
    #イメージオブジェクトの配列を渡して、LEDマトリクスにRSS情報を表示
    #関数内でRSS生データをImage化せず分けているのは、Image化は負荷低減のためにRSS更新に合わせた低頻度で動かしたいため
    i=0
    while i < len(rss_images):
        #上の行にチャンネルタイトルを点灯
        clear_display(matrix)
        matrix.SetImage(rss_images[i].channel['image'])

        #下の行に各アイテムタイトルを点灯し、スクロール処理
        j=0
        while j < rss_images[i].item['width']+DISPLAY_WIDTH:
            matrix.SetImage(rss_images[i].item['image'],offset_x=-j+DISPLAY_WIDTH, offset_y=16)

            #スクロール中にIRリモコンからの動作受付
            btn = poll_button()
            if btn is not None:
                match btn:
                    case "電源":
                        clear_display(matrix)
                        while True:
                            btn = ir.button_queue.get()
                            if btn == "電源":
                                return
                            time.sleep(0.1) #念のためのおまじない
                    case "暖色":
                        #今流れている記事をスキップ
                        break
                    case "白色":
                        #記事を先頭から再度読み込む
                        clear_display(matrix)
                        matrix.SetImage(rss_images[i].channel['image'])
                        j = 0
                        continue
                    case "全灯":
                        #記事をお気に入りとしてデータベースへ書き込む
                        RSSentry_to_SQLite(rss_images[i])
                        #一瞬保存を受け付けた旨を表示
                        clear_display(matrix)
                        matrix.SetImage(text_to_image("保存"),offset_x=DISPLAY_WIDTH/2-16,offset_y=DISPLAY_HEIGHT/2-8)
                        time.sleep(1)
                        #再度チャンネル名を描画
                        clear_display(matrix)
                        matrix.SetImage(rss_images[i].channel['image'])
            j += 1
            time.sleep(SCROLL_INTV)
        i += 1

def text_to_image(text,font=font16,color=(25,255,25),height=16):
        # 文字列を渡してマトリックス向けのImageを作る
        # テキストの描画サイズを取得
        bbox = ImageDraw.Draw(
            Image.new('RGB', (1, 1))
        ).textbbox((0, 0), text, font=font)

        width = bbox[2]+1 #最後の1ドットは空けないとマトリックスでスクロールがきれいに終わらない

        # 画像を生成して描画
        image = Image.new('RGB', (width, height), (0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.text((0, 0), text, fill=color, font=font)

        return image

if __name__ == '__main__':
    main()
