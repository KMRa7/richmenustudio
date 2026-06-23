# LINE Messaging API 中継プロキシ（プロトタイプ用サンプル）
# pip install flask flask-cors requests gunicorn
#
# ── 注意 ───────────────────────────────────────────────────────────
# これは「フロントからトークンを送り、そのまま転送する」プロトタイプ用の構成です。
# 本番では、このプロキシをバックエンドに統合し、トークンは DB に暗号化保存して
# サーバー側でのみ Authorization ヘッダーを付与してください（フロントに出さない）。
# ────────────────────────────────────────────────────────────────

import os
from flask import Flask, request, Response
from flask_cors import CORS
import requests

ALLOW_ORIGIN = os.environ.get("ALLOW_ORIGIN", "*")  # 管理ページのURLを指定推奨
app = Flask(__name__)
CORS(app, origins=ALLOW_ORIGIN, allow_headers=["Content-Type", "Authorization"])


@app.route("/<path:p>", methods=["GET", "POST", "DELETE", "OPTIONS"])
def proxy(p):
    if request.method == "OPTIONS":
        return ("", 204)
    # 画像アップロード（/content）は api-data.line.me、それ以外は api.line.me
    host = "https://api-data.line.me" if "/content" in p else "https://api.line.me"
    headers = {}
    auth = request.headers.get("Authorization")  # 管理ページから来たトークンを転送
    if auth:
        headers["Authorization"] = auth
    ct = request.headers.get("Content-Type")
    if ct:
        headers["Content-Type"] = ct
    r = requests.request(request.method, f"{host}/{p}", headers=headers, data=request.get_data())
    return Response(r.content, r.status_code,
                    content_type=r.headers.get("Content-Type", "application/json"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))


# ── 主要エンドポイント早見表 ──────────────────────────────────────
# 一覧:      GET    /v2/bot/richmenu/list
# 登録:      POST   /v2/bot/richmenu                      （ボディ= createRichMenu JSON）
# 画像:      POST   /v2/bot/richmenu/{id}/content         （バイナリ, Content-Type: image/png|jpeg）
# デフォルト: POST   /v2/bot/user/all/richmenu/{id}
# 削除:      DELETE /v2/bot/richmenu/{id}
# エイリアス作成: POST   /v2/bot/richmenu/alias            （{richMenuAliasId, richMenuId}）
# エイリアス削除: DELETE /v2/bot/richmenu/alias/{aliasId}
