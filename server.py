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

#保存した記事の一覧を、ブラウザで取得するための機能提供
#flaskで開発サーバーを立て、bookmark.sqlite3へクエリを送り、HTMLを作成する
#tailscaleのVPN環境下想定
#HTML部分はAI丸投げ

import html
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit
import subprocess

from flask import Flask, abort, redirect, request, url_for


app = Flask(__name__)
DATABASE = Path(__file__).parent / "bookmark.sqlite3"
PAGE_SIZE = 200
URL_PATTERN = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
COLUMNS = ("id", "channel", "title", "time")


def get_connection():
	connection = sqlite3.connect(DATABASE)
	connection.row_factory = sqlite3.Row
	return connection


def render_cell(value):
	text = "" if value is None else str(value)
	return html.escape(text)


def render_id(value, url):
	label = html.escape("" if value is None else str(value))
	if is_valid_url(url):
		return (
			f'<a href="{url_for("open_bookmark", bookmark_id=int(value))}" '
			f'target="_blank" rel="noopener noreferrer">{label}</a>'
		)
	return label


def is_valid_url(url):
	text = "" if url is None else str(url)
	if not URL_PATTERN.fullmatch(text):
		return False
	parsed = urlsplit(text)
	return parsed.scheme.lower() in ("http", "https") and bool(parsed.netloc)


@app.route("/")
@app.route("/table")
def show_table():
	is_check = request.args.get("is_check", "0")
	if is_check not in ("0", "1", "all"):
		abort(400)

	offset = max(0, int(request.args.get("offset", "0")))
	with closing(get_connection()) as connection:
		query = (
			"SELECT id, channel, title, URL, time "
			"FROM bookmark "
			"WHERE (URL IS NULL OR id = ("
			"SELECT MIN(duplicate.id) FROM bookmark AS duplicate "
			"WHERE duplicate.URL = bookmark.URL"
			"))"
		)
		parameters = []
		if is_check != "all":
			query += " AND is_check = ?"
			parameters.append(int(is_check))
		query += " ORDER BY id LIMIT ? OFFSET ?"
		parameters.extend((PAGE_SIZE, offset))
		rows = connection.execute(query, parameters).fetchall()
		has_next = len(rows) == PAGE_SIZE

	header = "".join(f"<th>{html.escape(column)}</th>" for column in COLUMNS)
	body_rows = "".join(
		"<tr>" + "".join(
			f'<td data-label="{html.escape(column, quote=True)}">'
			f"{render_id(row['id'], row['URL']) if column == 'id' else render_cell(row[column])}</td>"
			for column in COLUMNS
		) + "</tr>"
		for row in rows
	)
	if not rows:
		body_rows = f'<tr class="empty-row"><td colspan="{len(COLUMNS)}">データがありません。</td></tr>'

	filter_options = "".join(
		f'<option value="{value}"{" selected" if is_check == value else ""}>{label}</option>'
		for value, label in (
			("0", "未チェック"),
			("1", "チェック済み"),
			("all", "すべて"),
		)
	)
	filter_form = (
		'<form class="filter-form" method="get" action="/">'
		'<label for="is_check">表示するレコード: </label>'
		f'<select id="is_check" name="is_check" onchange="this.form.submit()">{filter_options}</select>'
		'</form>'
	)
	navigation = []
	if offset:
		navigation.append(
			f'<a href="/?is_check={is_check}&offset={max(0, offset - PAGE_SIZE)}">前のページ</a>'
		)
	if has_next:
		navigation.append(
			f'<a href="/?is_check={is_check}&offset={offset + PAGE_SIZE}">次のページ</a>'
		)
	navigation_html = (
		f'<nav class="pagination">{"".join(navigation)}</nav>' if navigation else ""
	)
	body = (
		f"{filter_form}{navigation_html}"
		f"<div class=\"table-wrap\"><table><thead><tr>{header}</tr></thead>"
		f"<tbody>{body_rows}</tbody></table></div>{navigation_html}"
	)
	return page(body)


@app.route("/bookmark/<int:bookmark_id>/open")
def open_bookmark(bookmark_id):
	with closing(get_connection()) as connection:
		row = connection.execute(
			"SELECT URL FROM bookmark WHERE id = ?", (bookmark_id,)
		).fetchone()
		if row is None or not is_valid_url(row["URL"]):
			abort(404)

		connection.execute(
			"UPDATE bookmark SET is_check = 1 WHERE id = ?", (bookmark_id,)
		)
		connection.commit()

	return redirect(row["URL"])


def page(body):
	return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>ブックマーク</title>
  <style>
	body {{ font-family: sans-serif; margin: 2rem; color: #222; }}
	.filter-form {{ display: flex; align-items: center; flex-wrap: wrap; gap: .5rem; margin-bottom: 1rem; }}
	select, button {{ min-height: 2.75rem; padding: .5rem .75rem; font: inherit; }}
	.pagination {{ display: flex; justify-content: space-between; gap: 1rem; margin: 1rem 0; }}
	.table-wrap {{ overflow-x: auto; }}
	table {{ border-collapse: collapse; width: 100%; }}
	th, td {{ border: 1px solid #ccc; padding: .5rem; text-align: left; }}
	th {{ background: #f2f2f2; }}
	td {{ overflow-wrap: anywhere; }}
	@media (max-width: 600px) {{
	  body {{ margin: .75rem; }}
	  .filter-form {{ align-items: stretch; flex-direction: column; }}
	  select, button {{ width: 100%; }}
	  .pagination {{ margin: .75rem 0; }}
	  .table-wrap {{ overflow: visible; }}
	  table, tbody, tr, td {{ display: block; width: 100%; box-sizing: border-box; }}
	  thead {{ display: none; }}
	  tr {{ border: 1px solid #ccc; border-radius: .5rem; margin-bottom: .75rem; padding: .25rem .75rem; }}
	  td {{ display: grid; grid-template-columns: minmax(5rem, 28%) minmax(0, 1fr); gap: .5rem; border: 0; border-bottom: 1px solid #eee; padding: .65rem 0; }}
	  td:last-child {{ border-bottom: 0; }}
	  td::before {{ content: attr(data-label); font-weight: bold; }}
	  .empty-row td {{ display: block; border: 0; text-align: center; }}
	  .empty-row td::before {{ content: none; }}
	}}
  </style>
</head>
<body>{body}</body>
</html>"""

def run():
	#tailscale環境のIPを取得し、そのIPでサーバーを建てる
    result = subprocess.run(
    ['tailscale', 'ip', '-4'],
    capture_output=True,
    text=True,
    check=True
    )
    ip = result.stdout.strip()

    app.run(host=ip, port=int(os.environ.get("PORT", "5000")), debug=False)

if __name__ == "__main__":
	run()