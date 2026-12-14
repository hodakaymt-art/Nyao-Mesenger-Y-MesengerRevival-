# Nyao! Messenger for the Web — fan revival

2010年頃のウェブ版メッセンジャー(BETA)風のブラウザ版メッセンジャー「Nyao!」と、
それをつなぐ自宅サーバー(Y! Messenger Mobile の revival サーバー)です。
iOS / Android の旧アプリとブラウザの間で、メッセージを送り合えます。

> **非公式のファンによる復活プロジェクトです。Yahoo! Inc.(Yahoo Japan)とは一切関係ありません。**
> 画像・ロゴ・公式のコードは含みません。LAN内で自分のサーバーにつなぐためのものです。

*An unofficial fan revival of the web messenger and a home server for the old mobile clients. Not affiliated with Yahoo! Inc.*

## 使い方
```
python ymrevival_server.py            # ポート80。--port で変更可
```
ブラウザで `http://<PCのIP>/` を開き、**サインイン**を押すと別ウィンドウが開きます。ID(既定 `nyao_taro`)とパスワードを入力してください。初回は、そのIDとパスワードでIDが作られます。
「サインインを維持する」にチェックすると、次回から自動で入ります。
- 「ログインを隠してサインイン」: 他の人にはオフラインに見えます(Invisible)
- 言語は画面下の English / 日本語 で切り替え(`?lang=en` でも可)
- IDの既定値を変える: `--web-user nyao_jiro`

携帯アプリ側の手順は `ANDROID_README.txt`、ブラウザ版の詳細は `WEB_README.txt` を見てください。

## ファイル
| | |
|---|---|
| `ymrevival_server.py` | サーバー本体(Python 3.6+、標準ライブラリのみ) |
| `web/` | ブラウザ版(HTML / CSS / JS。ES5 なので古いブラウザでも動く) |
| `config.properties` | Android アプリの接続先設定 |

## 公開するとき
`ym_data.json`(アカウントのハッシュと署名鍵)と `ym_server.log`(LANのIPが入る)は `.gitignore` に入れてあります。
Android 用のAPKはこのリポジトリに含めていません(元の配布条件を確認のうえ、別途用意してください)。

## 注意
HTTP 平文なので、LAN内だけで使ってください。パスワードは実在のサービスと同じものを使わないでください。インターネットには公開しないこと。
