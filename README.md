# ハンドオフ: LINE公式アカウント リッチメニュー管理ツール（RichMenu Studio）

このパッケージは、HTMLで作成した**動作するプロトタイプ**を、保守・機能追加が可能な**本番アプリ**として実装し直すための引き継ぎ資料です。開発者（または Claude Code）はこの README だけで全体像を把握し、実装できます。

---

## 1. 概要

複数の店舗（LINE公式アカウント）のリッチメニューを、チームで作成・編集・公開・管理するための社内向け Web ツール。プロ向けの高密度ダッシュボードUI。

主な機能:
- 店舗ごとのリッチメニュー管理（複数店舗対応）
- リッチメニューの作成・編集（画像アップロード、タップ領域のドラッグ/リサイズ/px指定、テンプレート）
- **複数枚（タブ切替）対応** — 1メニューに複数ページ、`richmenuswitch` でタブ切替、エイリアス自動生成
- アクション設定（URI / message / postback / richmenuswitch）
- プレビュー（実機イメージ＋タブ切替動作）
- バージョン管理（保存・復元）／アクティビティ履歴
- ユーザー認証・ロール権限（管理者 / 通常メンバー / 研修中メンバー）
- 承認ワークフロー（研修中メンバーの公開は承認制、差し戻し可）
- LINE Messaging API 連携（登録・更新・削除・デフォルト設定）

---

## 2. このパッケージのファイルについて

| ファイル | 内容 |
|---|---|
| `RichMenu Studio.dc.html` | プロトタイプ本体（HTML + JavaScript の単一ファイル）。**設計リファレンス**であり、本番コードとしてそのまま使うものではありません。 |
| `support.js` | プロトタイプを動かすためのランタイム（社内ツール由来）。本番では不要。 |
| `proxy/line_proxy.py` | LINE API 中継プロキシのサンプル（Flask）。本番でもほぼそのまま流用可。 |
| `README.md` | 本書。 |

`.dc.html` は「Design Component」という独自形式で書かれています。本番では**この見た目と挙動を、ターゲット環境（後述の推奨スタック）の標準的なパターンで作り直してください。** ロジックは JavaScript で書かれているため、データ構造・状態遷移・権限ルールはそのまま移植できます。

### フィデリティ
**ハイファイ（hifi）**: 色・タイポグラフィ・余白・インタラクションはすべて最終形です。UIはピクセル単位で忠実に再現してください。デザイントークンは第8章に記載。

---

## 3. 推奨する本番アーキテクチャ

「後からコードを修正・機能追加できる」ことが目的なので、一般的で保守しやすい構成を推奨します。

```
┌─────────────────────────────────────────────────────────┐
│  フロントエンド (Next.js / React + TypeScript)            │
│   - このプロトタイプのUIを移植                            │
│   - 状態管理: React Query + Zustand など                  │
└───────────────┬─────────────────────────────────────────┘
                │ REST / tRPC
┌───────────────▼─────────────────────────────────────────┐
│  バックエンド (Next.js API Routes / NestJS / FastAPI)     │
│   - 認証（NextAuth / Auth.js、または自前JWT）             │
│   - DB アクセス（Prisma など）                            │
│   - LINE API 呼び出し（トークンはサーバー側で付与）       │
└───────────────┬─────────────────────────────────────────┘
                │
       ┌────────▼────────┐        ┌──────────────────────┐
       │  DB (PostgreSQL) │        │  LINE Messaging API   │
       │  + 画像ストレージ │        │  api.line.me          │
       │  (S3 / R2 等)    │        │  api-data.line.me     │
       └─────────────────┘        └──────────────────────┘
```

推奨スタック（一例。チームの既存資産があればそれに合わせてください）:
- **フロント**: Next.js (App Router) + TypeScript + Tailwind CSS
- **バックエンド**: Next.js API Routes（小規模なら一体型が楽）
- **DB**: PostgreSQL + Prisma ORM
- **認証**: Auth.js (NextAuth) — メール+パスワード／SSO
- **画像保存**: S3 互換ストレージ（Cloudflare R2 / AWS S3）。リッチメニュー画像は最大1MB。
- **ホスティング**: Vercel / Render / Cloud Run など
- **LINE連携**: サーバー側からのみトークンを使用（フロントにトークンを置かない）

> プロトタイプではデータはブラウザのメモリ＋localStorage に保持し、LINE連携は中継プロキシ経由で「画面からトークンを入力」する設計でした。本番では**トークンはDBに暗号化保存し、サーバー側でのみ使用**してください（フロントには出さない）。

---

## 4. データモデル

プロトタイプの状態から抽出したスキーマ。Prisma 風に記述します。

```prisma
model User {
  id        String   @id @default(cuid())
  name      String
  email     String   @unique
  passwordHash String          // プロトタイプは平文。本番はハッシュ必須
  role      Role     @default(MEMBER)   // ADMIN | MEMBER | TRAINEE
  status    UserStatus @default(ACTIVE) // ACTIVE | SUSPENDED
  color     String   // アバター背景色
  createdAt DateTime @default(now())
}
enum Role { ADMIN MEMBER TRAINEE }
enum UserStatus { ACTIVE SUSPENDED }

model Store {
  id        String   @id @default(cuid())
  name      String
  lineId    String   // 例: @wakuwaku-sby
  channelAccessToken String?  // 暗号化して保存。店舗ごとに異なる
  menus     RichMenu[]
}

model RichMenu {
  id           String   @id @default(cuid())
  store        Store    @relation(fields: [storeId], references: [id])
  storeId      String
  name         String                  // 管理用の名前
  size         MenuSize @default(LARGE) // LARGE(2500x1686) | SMALL(2500x843)
  status       MenuStatus @default(DRAFT) // DRAFT | IN_REVIEW | PUBLISHED
  changesRequested Boolean @default(false) // 差し戻し中フラグ
  reviewComment String?
  reviewById   String?
  isDefault    Boolean  @default(false) // 店舗内で1つだけ true
  chatBarText  String                  // トークルームメニューのテキスト(最大14字)
  defaultBehavior MenuBehavior @default(SHOWN) // SHOWN | COLLAPSED
  lineRichMenuId String?               // LINE発行のrichmenu-xxxx（先頭ページのID）
  lockedById   String?                 // 編集ロック保持者（排他編集）
  updatedAt    DateTime @updatedAt
  updatedById  String
  activePageId String?                 // エディタで開いているページ
  pages        Page[]
  versions     Version[]
  activities   Activity[]
}
enum MenuSize { LARGE SMALL }
enum MenuStatus { DRAFT IN_REVIEW PUBLISHED }
enum MenuBehavior { SHOWN COLLAPSED }

model Page {
  id        String  @id @default(cuid())
  menu      RichMenu @relation(fields: [menuId], references: [id])
  menuId    String
  name      String          // タブ名（例: メイン, サブ）
  imageUrl  String?         // ページごとの画像
  order     Int
  areas     Area[]
}

model Area {
  id      String @id @default(cuid())
  page    Page   @relation(fields: [pageId], references: [id])
  pageId  String
  // 座標は % で保持（0–100）。LINE送信時に px へ変換
  x       Float
  y       Float
  w       Float
  h       Float
  action  Json   // 下記 Action 構造（type により可変）
}

model Version {
  id        String @id @default(cuid())
  menuId    String
  label     String   // v1, v2 ...
  note      String
  userId    String
  createdAt DateTime @default(now())
  snapshot  Json     // pages/activePageId/name/chatBarText/defaultBehavior の完全コピー
  isCurrent Boolean  @default(false)
}

model Activity {
  id        String @id @default(cuid())
  menuId    String
  userId    String
  text      String   // 「をLINEへ公開しました」など
  createdAt DateTime @default(now())
}
```

### Action 構造（Area.action）
`type` により持つフィールドが変わります（LINE API のアクション仕様に準拠）:

| type | フィールド | LINE送信時の形 |
|---|---|---|
| `uri` | `label?`, `uri` | `{type:"uri", label?, uri}` |
| `message` | `text` | `{type:"message", text}` |
| `postback` | `data`, `displayText?` | `{type:"postback", data, displayText?}` |
| `richmenuswitch` | `target`(=切替先PageのID), `label?` | `{type:"richmenuswitch", richMenuAliasId, data:"switch", label?}` |

> **重要（複数枚）**: `richmenuswitch` の `target` はアプリ内の Page ID。LINE送信時には、各ページに割り当てた**エイリアスID**（例: `<menuId>-p1`、使用可能文字は小文字英数・`-`・`_`）に変換します。

---

## 5. 画面・ビュー一覧

すべて日本語UI。サイドバー（左212px固定・ダーク `#14171c`）+ メインエリアの2カラム。

### 5-1. ログイン / 新規登録
- メール+パスワード。デモアカウントのワンタップlog inはプロトタイプ専用（本番は削除）。
- **停止中(SUSPENDED)ユーザーはログイン不可**（エラーメッセージ表示）。

### 5-2. 店舗一覧（トップ）
- カードグリッド（`minmax(330px,1fr)`）。各カード: 店舗名（インライン編集可）、LINE ID、メニュー数 / 公開中 / 承認待ちの3指標、**店舗ごとのチャネルアクセストークン入力＋接続テスト**、「この店舗を管理 →」。
- 「店舗を追加」は**全ロール可**。店舗名変更も全ロール可。
- プロキシ未設定時は警告バナー。

### 5-3. ダッシュボード（店舗内のメニュー一覧）
- ヘッダー: 「← 店舗一覧」、パンくず、店舗名+LINE ID、「新規メニューを作成」。
- 統計4枚（登録 / 公開中 / 下書き / デフォルト設定中）。
- フィルタ（すべて / 自分の / 承認待ち / 公開中）。
- テーブル: サムネ（タップ領域を重ねた縮小プレビュー）、名前（+デフォルト/複数枚/ロックのバッジ）、richMenuId、サイズ、領域数、状態バッジ、更新（最終編集者）、操作（編集/★デフォルト/⧉複製/🗑削除）。

### 5-4. エディタ（最重要画面）
3エリア構成: 左=キャンバス、右=設定パネル、上=ツールバー。

- **トップバー**: 「← 一覧」、メニュー名+状態バッジ+ロック表示、エディタ/プレビュー切替タブ、履歴ボタン、`</>` API、公開系プライマリボタン（ロールにより変化、第6章）。
- **ページタブ（複数枚）**: キャンバス上部にタブ。各タブ=番号+名前+✎(改名)+×(削除)。「＋ページ追加」（最大5枚）。1枚のときは ✎/× 非表示。
- **ツールバー**: サイズ切替（大/小）、操作モード（選択・移動 / 領域を描く）、領域数カウンタ。
- **キャンバス**: 画像背景（未設定時は市松模様＋ガイド）。タップ領域を半透明青のボックスで表示。選択中は8方向リサイズハンドル。ドラッグ移動・リサイズ可。「領域を描く」モードでドラッグ新規作成。
- **画像**: 「画像をアップロード」「画像を削除」（**ページごとに独立**）。
- **テンプレート**: 全面/2分割/3分割/4分割/6分割/上1下2/上2下1（小サイズは全面/2分割/3分割）。
- **右パネル**: メニュー設定（名前・チャットバーテキスト・表示形式）、タップ領域リスト、選択領域の詳細（**X/Y/幅/高さをpx入力**、アクション種別＋種別ごとの入力）、フッター（バージョン保存 / ★デフォルトに / 複製 / 削除）。

### 5-5. プレビュー
- iPhone風フレーム内にトーク画面＋リッチメニュー。複数枚はメニュー上にタブバー、`richmenuswitch` 領域タップでページ切替が動作。右に情報パネル。

### 5-6. 承認待ち（管理者のみ・サイドバー）
- `IN_REVIEW` のメニュー一覧（バッジ件数付き）。

### 5-7. アクティビティ
- 全メニューの操作履歴フィード。

### 5-8. 設定
- **APIプロキシ（全店舗共通）**: プロキシURL設定（管理者のみ）、プロキシのコードをコピー。
- **メンバーと権限**: 一覧、ロール変更（管理者のみ）、**停止/再開・削除（管理者のみ・自分以外）**。

### 5-9. バージョン履歴（ドロワー）
- タイムライン表示。「現在の状態を保存」、各バージョンに「この状態に復元」（スナップショットがあるもの）。

### 5-10. API連携モーダル（`</>` API）
- 登録/更新/削除の3フロー説明。`createRichMenu` リクエストボディJSONをコピー（複数枚はページ配列＋エイリアス計画）。画像ダウンロード。

---

## 6. ロール権限マトリクス

| 操作 | 管理者 ADMIN | 通常 MEMBER | 研修中 TRAINEE |
|---|---|---|---|
| メニュー作成・編集 | ✓ | ✓ | ✓ |
| LINEへ直接公開 | ✓ | ✓ | ✗（公開申請のみ） |
| 公開の承認 / 差し戻し | ✓ | ✗ | ✗ |
| デフォルトに設定 | ✓ | ✓ | ✗ |
| 公開中メニューの削除 | ✓ | ✗（下書き/承認待ちは可） | ✗ |
| 編集ロックの解除（引き継ぎ） | ✓ | ✗ | ✗ |
| 店舗の追加・名称変更 | ✓ | ✓ | ✓ |
| メンバーのロール変更・停止・削除 | ✓ | ✗ | ✗ |
| プロキシURL設定 | ✓ | ✗ | ✗ |

### 承認ワークフロー（ステータス遷移）
```
DRAFT ──(研修中: 公開申請)──▶ IN_REVIEW ──(管理者: 承認)──▶ PUBLISHED
  ▲                              │
  └────(管理者: 差し戻し+コメント)─┘   ← changesRequested=true, reviewComment保存
通常/管理者は DRAFT ──(公開)──▶ PUBLISHED へ直接遷移可
```
- 編集ロック: メニューを開くと `lockedById` に自分をセット。他人がロック中は読み取り専用。管理者は「引き継ぎ」で解除可能。一覧へ戻ると自分のロックは解放。
- 編集が入ると `IN_REVIEW`/`PUBLISHED` は `DRAFT` に戻る（invalidate）。

---

## 7. LINE Messaging API 連携

### 座標変換
領域は % で保持。送信時に px へ:
```
W = 2500
H = (size === 'small' ? 843 : 1686)
bounds = { x: round(area.x/100*W), y: round(area.y/100*H),
           width: round(area.w/100*W), height: round(area.h/100*H) }
```

### 単一ページの公開フロー
1. `POST /v2/bot/richmenu`（ボディ= size/selected/name/chatBarText/areas）→ richMenuId 取得
2. `POST {api-data}/v2/bot/richmenu/{id}/content`（画像バイナリ, Content-Type: image/png|jpeg）
3. デフォルトなら `POST /v2/bot/user/all/richmenu/{id}`
4. 旧 richMenuId があれば `DELETE /v2/bot/richmenu/{old}`

### 複数ページ（タブ切替）の公開フロー
1. 各ページについて 1〜2 を実行し、それぞれの richMenuId を取得
2. 各ページにエイリアスを作成:
   `POST /v2/bot/richmenu/alias` `{ richMenuAliasId: "<menuId>-pN", richMenuId }`
   （既存エイリアスは事前に `DELETE /v2/bot/richmenu/alias/{aliasId}`）
3. `richmenuswitch` アクションの `richMenuAliasId` が、上記エイリアスIDを指す
4. デフォルトは先頭ページの richMenuId に設定

`selected` フィールド = `defaultBehavior !== 'collapsed'`（初期表示するか）。

### トークンの扱い（本番方針）
- **トークンは絶対にフロントに置かない。** DBに暗号化保存し、サーバー側で `Authorization: Bearer` を付与。
- ブラウザから `api.line.me` は直接呼べない（CORS）。サーバー（API Routes）経由で呼ぶ。
- 参考プロキシ `proxy/line_proxy.py` は「フロントからトークンを送る」プロトタイプ用。本番ではバックエンドに統合し、トークンはサーバー保持に変更すること。

---

## 8. デザイントークン

### カラー
| 用途 | 値 |
|---|---|
| プライマリ（青） | `#1f6feb` |
| LINEグリーン / 公開 | `#06c755` / `#15a05a` |
| サイドバー背景 | `#14171c`（境界 `#23272e`） |
| ページ背景 | `#eef0f3` / エディタ `#f4f5f7` |
| カード/パネル | `#ffffff`（境界 `#e3e6ea` / `#eef0f2`） |
| テキスト | 主 `#1b1f24` / 副 `#6b7280` / 淡 `#9aa1aa` |
| 入力境界 | `#d8dce1` |
| 状態: 下書き | bg `#eef0f2` / fg `#6b7280` |
| 状態: 承認待ち | bg `#e7f0ff` / fg `#1f6feb` |
| 状態: 公開中 | bg `#e3f5ea` / fg `#15a05a` |
| 状態: 要修正 | bg `#fdeaea` / fg `#d6453c` |
| 複数枚バッジ | bg `#ece4fb` / fg `#7048e8` |
| 警告 | bg `#fdf6e3` / 境界 `#f0e2c0` / fg `#b7791f` |
| タップ領域 | 枠 `rgba(31,111,235,.55)` / 塗り `rgba(31,111,235,.07)`、選択時 `#1f6feb` |

### タイポグラフィ
- 本文: `'Noto Sans JP', sans-serif`（400/500/700）。基準 13px。
- 等幅（ID・座標・日時）: `'IBM Plex Mono', monospace`。
- 見出し h1: 20px/700、セクション見出し: 11px/700・大文字・letter-spacing .04em。

### スペーシング・形状
- 角丸: 入力/ボタン 7–8px、カード 9–12px、バッジ 4–5px。
- 影: カード `0 1px 3px rgba(0,0,0,.08)`、キャンバス `0 2px 10px rgba(0,0,0,.06)`、モーダル `0 20px 60px rgba(0,0,0,.3)`。
- サイドバー幅 212px、右パネル 332px。

### スナップ
- 座標は既定で自由（1px単位）。グリッドスナップ ON 時は 25px グリッドに吸着。

---

## 9. プロトタイプで「モック」だった部分（本番で実装が必要）

| 項目 | プロトタイプ | 本番でやること |
|---|---|---|
| データ永続化 | ブラウザメモリ + localStorage | DB（第4章スキーマ） |
| 認証 | 平文パスワード照合 | ハッシュ化＋セッション/JWT、SSO検討 |
| トークン保持 | 画面入力 → localStorage | DBに暗号化、サーバー側でのみ使用 |
| 画像 | data URL をメモリ保持 | オブジェクトストレージにアップロード、URL保持 |
| LINE API | プロキシ経由（任意） | バックエンドに統合、本番トークンで実行 |
| 編集ロック | クライアント状態のみ | サーバー側で排他制御（楽観ロック等）＋リアルタイム通知検討 |
| アクティビティ/バージョン | メモリ | DBに永続化 |

---

## 10. 移行ステップ（推奨順）

1. リポジトリ作成、推奨スタックの雛形を用意（Next.js + Prisma + Auth.js）。
2. 第4章のスキーマで DB を構築、マイグレーション。
3. 認証（ログイン・ロール・停止）を実装。
4. 店舗一覧 → ダッシュボード → エディタの順にUIを移植（`RichMenu Studio.dc.html` を見ながらピクセル忠実に）。
5. リッチメニューのCRUD・ページ・領域・アクションのAPIを実装。
6. 画像アップロード（ストレージ連携）。
7. LINE Messaging API 連携（単一→複数枚＋エイリアス）。
8. 承認ワークフロー・バージョン・アクティビティ。
9. デプロイ、店舗ごとのトークン登録、本番テスト。

---

## 11. 実装の参照方法

`RichMenu Studio.dc.html` を開くと全画面・全挙動を確認できます。JavaScript ロジック（`class Component`）に、データ生成（`seedMenus` / `seedStores` / `seedMembers`）、状態遷移、権限判定、LINE API 呼び出し（`apiCreate` / `apiUploadImage` / `apiSetDefault` / `apiDelete` / `apiCreateAlias` / `publishLive`）、ペイロード生成（`buildPayload` / `buildAction` / `buildMultiPlan`）がすべて含まれています。本番のサーバー実装の仕様書として利用してください。
