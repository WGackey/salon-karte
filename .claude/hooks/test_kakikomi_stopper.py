#!/usr/bin/env python3
"""書き込みストッパーの試験。名前・口座・金額・パスワード・鍵はぜんぶ作り物。
使い方: python3 .claude/hooks/test_kakikomi_stopper.py"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "kakikomi_stopper.py")
ROOT = os.path.dirname(os.path.dirname(HERE))

# このファイル自身が止まらないように、つなげて作る
N = "楓" + "太"                       # 作り物の名前
CHO = "貯" + "金"
KOU = "普通" + "預金 "
NUM = "0000" + "000"
KIN = CHO + "は 1,234," + "000円"

STOPS = {
    "名前": "今日は%sの運動会" % N,
    "名前（ローマ字・大文字）": "KAEDE" + "TA birthday",
    "口座の形": KOU + NUM,
    "口座の一覧": "みほん銀行 " + "さくら支店",
    "家計の金額": KIN,
    "家計の金額（全角）": "手" + "取り　２３４，０００" + "円",
    "家計の金額（万）": "生活" + "費は月 23." + "4万くらい",
    "家計の金額（¥）": "総資" + "産 ¥234," + "000",
}
HIMOKU = ("特別費 固定費 変動費 予備費 食費 外食費 外食代 日用品費 日用品代 住居費 通信費 スマホ代 携帯代 サブスク費 サブスク代 "
          "電気代 ガス代 水道代 水道料金 ガソリン代 灯油代 保険料 医療費 交際費 娯楽費 趣味娯楽 趣味・娯楽 被服費 美容費 学費 習い事 "
          "給食費 教育費 教育資金 旅行費 旅行資金 帰省費 車検代 固定資産税 冠婚葬祭 使途不明金 お小遣い 仕送り 積立 積立投資 "
          "余剰資金 代表口座 生活防衛資金 貯金 残業代 給料").split()
PW = "Mihon" + "Pass#2468"             # 作り物のパスワード
KEY = "Zz9Yy8Xx7Ww6" + "Vv5Uu4Tt3Ss2Rr1Qq0Pp9"
KAGI = {
    "パスワード：のあと": "パスワード" + "：" + PW,
    "パスワードは～": "Wi-Fi のパスワード" + "は %s だよ" % PW,
    "パスワード（どこかの）": "パスワード" + "（ルーター）: " + PW,
    "表の中のパスワード": "| ログイン | パスワード" + " | %s |" % PW,
    "太字のパスワード": "- **パスワード" + "**: `%s`" % PW,
    "PW: のあと": "taro / P" + "W: " + PW,
    "暗証番号": "暗証" + "番号：2468",
    "password= のあと": "pass" + "word=" + PW,
    "設定ファイル（JSON）": '{"pass' + 'word": "%s"}' % PW,
    "コードに直接書いた文字": 'DB_PASS' + 'WORD = "himawari-no-hana"',
    "APIキー": "API" + "キー: " + KEY,
    "api_key=": "api_" + 'key = "%s"' % KEY,
    "トークン": "access_to" + "ken: " + KEY,
    "GitHub の鍵": "メモ gh" + "p_" + "a1B2" * 9,
    "Google の鍵": "AI" + "za" + "a1B2c" * 7,
    "AWS の鍵": "AK" + "IA" + "ABCD2345EFGH6789",
    "AI の鍵": "s" + "k-ant-" + "a1B2-" * 6,
    "Slack の鍵": "xo" + "xb-" + "1234567890-" * 2 + "abcdef",
    "JWT": "ey" + "J" + "a1B2" * 5 + ".ey" + "J" + "a1B2" * 5 + "." + "a1B2" * 5,
    "秘密鍵の書き出し": "-----BEGIN " + "RSA PRIVATE KEY-----",
    "アドレスの中のパスワード": "https://taro:" + PW.replace("#", "") + "@example.jp/x",
    "Bearer のあと": 'Authorization: "Bea' + 'rer %s"' % KEY,
}
KAGI_NASHI = {
    "決まりの文": "パスワードは入力しない。パスワード・口座番号・ログイン情報は書かない",
    "値が空": "パスワード：",
    "値が空（コード）": 'password = ""; token = None; api_key: null',
    "見本の書き方": "パスワード: ******** ／ password=your-password ／ api_key=<ここに鍵> ／ password: xxxxxxxx",
    "環境変数": 'KEY = os.environ["YOUTUBE_API_KEY"]; password = process.env.DB_PASSWORD1',
    "GitHub の自動の鍵": "GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}",
    "入れ物の名前だけ": "https://x-access-token:$TOKEN@github.com/a/b と -H 'Authorization: Bearer $TOKEN'",
    "決まりの説明": "パスワードは8文字以上、暗証番号は4桁、合言葉は 2026-12-29 に変えた。暗証番号は 2026 年に変更",
    "AI のトークンの量": "トークン: 250000、約2.5万トークン、token: 1,234,567",
    "管理ソフトの名前": "パスワード: 1Password で管理",
    "画面の部品": '<input id="pin" type="password" autocomplete="current-password" maxlength="8">',
    "プログラムの名前": 'const token = getToken2(); password: form.password1.value, if(pin === S.parentPin2)',
    "はじめの番号（全部同じ字）": 'parentPin: "0000"',
    "しくみの説明": "カギは AES-GCM の 256ビット・合言葉は PBKDF2-SHA256 の要約で確かめる",
    "コミットの番号": "コミット 3f2a9c1b7d5e8f60412a3b4c5d6e7f8091a2b3c4",
}
PASSES = {
    "動画の長さ": "3:00:46（260,304コマ）、3840×2160、24fps",
    "ファイルの大きさ": "完成は 16.9GB、空きは 85GB、部品 7,000,000 バイト",
    "物の値段": "マイクは 12,800円、送料 500円",
    "株の話": "取得単価 1,234円・評価額 123,400円・1株純資産 2,345.67円・純資産 123億円",
    "制度の線": "給与だけなら年収" + "123万円以下、上限は 58万円",
    "再生数": "登録者 1,234人・再生 12,345回・収入の条件は 4,000時間",
    "日付やID": "2026-12-29 14:16 task 1234567 / 20261229",
    "似た言葉": "%s模様の背景、夕焼け色" % N,
    "お手伝いの点": "ボーナス+" + "50円、残高 120円",
    "ふつうの文": "引き継ぎメモを12,000字までに整理",
    "費目の名前だけ": "特別費・固定費・食費の予算は家計メモを見る。積立と保険料は毎月15日に引き落とし",
    "費目のそばの、金額でない数": "通信費の記事は 12,000字、サブスク代の動画は 3万回再生、積立の回は 1,234人が登録",
    "税や制度の線": "医療費" + "控除は 10万円を超えた分、保険料" + "控除は 12万円まで、積立投資枠" + "は年 120万円、積立の上限は" + "月 10万円",
    "会社の決算の言葉": "特別費用" + "は 1,200万円。固定費" + "は 1,234百万円。変動費" + "は 56億円。保険料" + "は 2,345億円",
    "優待の券": "車検時の優待券 10,000円、外食の優待券 3,000円、日用品の詰め合わせ 2,000円",
}


def run(cmd, cwd, env, stdin=None):
    return subprocess.run(cmd, cwd=cwd, env=env, input=stdin, capture_output=True, text=True, encoding="utf-8")


def main():
    bad = []

    def expect(label, got, want):
        ok = got == want
        print(("○ " if ok else "× ") + label)
        if not ok:
            bad.append(label)

    with tempfile.TemporaryDirectory() as t:
        lst = os.path.join(t, "list.txt")
        with open(lst, "w", encoding="utf-8") as f:
            f.write("# 作り物\n名前: %s\n名前: %s\n口座: %s\n除く: %s模様\n" % (N, "kaede" + "ta", "みほん銀行 " + "さくら支店", N))
        env = dict(os.environ, KAKIKOMI_LIST=lst, HOME=t, USERPROFILE=t, GIT_CONFIG_NOSYSTEM="1",
                   GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com", PYTHONDONTWRITEBYTECODE="1")
        remote, repo = os.path.join(t, "remote.git"), os.path.join(t, "repo")
        run(["git", "init", "-q", "--bare", remote], t, env)
        run(["git", "init", "-q", "-b", "main", repo], t, env)
        run(["git", "remote", "add", "origin", remote], repo, env)

        def hook(command, tool="Bash", cwd=repo, e=env, ti=None):
            return run([sys.executable, TOOL, "hook"], cwd, e, json.dumps(
                {"tool_name": tool, "cwd": cwd, "tool_input": ti or {"command": command}}))

        def put(name, text):
            p = os.path.join(repo, name)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(text + "\n")

        put("a.md", "はじめ")
        run(["git", "add", "."], repo, env)
        run(["git", "commit", "-qm", "はじめ"], repo, env)
        run(["git", "push", "-q", "-u", "origin", "main"], repo, env)

        print("--- 止まるはず（ファイルの中身・git add と commit をまとめた命令）")
        for k, v in STOPS.items():
            put("memo.md", "見出し\n" + v)
            r = hook('git add memo.md && git commit -m "メモ"')
            expect(k, r.returncode, 2)
            if N in r.stderr or NUM in r.stderr:
                bad.append(k + "：止めた文に中身が出ている")
        print("--- 家計簿の費目の言葉で止まるはず（%d語×3つの書き方）" % len(HIMOKU))
        for w in HIMOKU:
            got = []
            for kane in (" ¥3," + "400", "は月 2." + "1万くらい", "：5," + "600円"):
                put("memo.md", w + kane)
                got.append(hook("git add memo.md && git commit -m メモ").returncode)
            expect(w, got, [2, 2, 2])
        print("--- 止まらないはず")
        for k, v in PASSES.items():
            put("memo.md", v)
            expect(k, hook('git add -A && git commit -m "メモ" && git push').returncode, 0)

        print("--- パスワードや鍵：止まるはず")
        for k, v in KAGI.items():
            put("memo.md", v)
            r = hook("git add -A && git commit -m メモ")
            expect(k, (r.returncode, "パスワードや鍵" in r.stderr), (2, True))
            if PW in r.stderr or KEY in r.stderr or v in r.stderr:
                bad.append(k + "：止めた文に中身が出ている")
        print("--- パスワードや鍵：止まらないはず")
        for k, v in KAGI_NASHI.items():
            put("memo.md", v)
            expect(k, hook("git add -A && git commit -m メモ").returncode, 0)

        print("--- リポごとの「見ない」（kakikomi_jogai.txt）")
        tool2 = os.path.join(t, "kakikomi_stopper.py")
        with open(TOOL, "rb") as a, open(tool2, "wb") as b:
            b.write(a.read())
        with open(os.path.join(t, "kakikomi_jogai.txt"), "w", encoding="utf-8") as f:
            f.write("金額を見ない場所: renshu/\n金額の言葉から外す: 残高\n公開してよい鍵: app.html Google\n")

        def with_jogai(name, text):
            put(name, text)
            r = run([sys.executable, tool2, "hook"], repo, env, json.dumps(
                {"tool_name": "Bash", "cwd": repo, "tool_input": {"command": "git add -A && git commit -m x"}}))
            os.remove(os.path.join(repo, name))
            return r.returncode
        os.remove(os.path.join(repo, "memo.md"))
        expect("金額を見ない場所は、金額で止まらない", with_jogai("renshu/a.md", KIN), 0)
        expect("金額を見ない場所でも、名前では止まる", with_jogai("renshu/a.md", STOPS["名前"]), 2)
        expect("外した言葉は、金額で止まらない", with_jogai("b.md", "残" + "高 1,000" + "円"), 0)
        expect("外していない言葉は、金額で止まる", with_jogai("b.md", KIN), 2)
        expect("公開してよい鍵は、そのファイルなら止まらない", with_jogai("app.html", KAGI["Google の鍵"]), 0)
        expect("公開してよい鍵も、別のファイルなら止まる", with_jogai("c.md", KAGI["Google の鍵"]), 2)
        expect("そのファイルでも、別の種類の鍵なら止まる", with_jogai("app.html", KAGI["GitHub の鍵"]), 2)

        print("--- 書き方いろいろ")
        expect("コミット文の名前で止まる", hook('git commit -m "%s"' % STOPS["名前"]).returncode, 2)
        expect("GitHub の画面用の文（PR の本文）で止まる", hook("gh api repos/x/y/pulls -f body='%s'" % KIN).returncode, 2)
        put("body.json", json.dumps({"body": KIN}, ensure_ascii=False))
        expect("別ファイルで渡す本文で止まる", hook("gh api repos/x/y/pulls --input body.json").returncode, 2)
        expect("読むだけの gh は見ない", hook("gh api repos/x/y/pulls | grep %s" % N).returncode, 0)
        expect("GitHub 以外の命令は見ない", hook("echo %s > /dev/null" % N).returncode, 0)
        expect("git log・git diff は見ない", hook("git log --grep=%s; git diff" % N).returncode, 0)
        expect("GitHub の連携（書く）で止まる", hook("", "mcp__github__create_issue", ti={"body": KIN}).returncode, 2)
        expect("GitHub の連携（読む）は見ない", hook("", "mcp__github__get_issue", ti={"q": N}).returncode, 0)
        expect("add していない別ファイルでは止まらない", hook("git add a.md && git commit -m x").returncode, 0)
        expect("親フォルダから cd しても止まる", hook("cd repo && git add -A && git commit -m x", cwd=t).returncode, 2)
        expect("親フォルダから git -C でも止まる", hook("git -C repo add -A; git -C repo commit -am x", cwd=t).returncode, 2)
        run(["git", "add", "-A"], repo, env)
        run(["git", "commit", "-qm", "x"], repo, env)
        expect("コミット済みでも push で止まる", hook("git push").returncode, 2)

        print("--- git の入口（pre-push）")
        os.makedirs(os.path.join(repo, ".claude/hooks"))
        os.makedirs(os.path.join(repo, ".githooks"))
        for f in (".claude/hooks/kakikomi_stopper.py", ".githooks/pre-push"):
            with open(os.path.join(ROOT, f), "rb") as a, open(os.path.join(repo, f), "wb") as b:
                b.write(a.read())
            os.chmod(os.path.join(repo, f), 0o755)
        run(["git", "config", "core.hooksPath", ".githooks"], repo, env)
        r = run(["git", "push"], repo, env)
        expect("本物の git push が止まる", (r.returncode != 0, "書き込みストッパー" in r.stderr), (True, True))
        expect("リモートに届いていない", run(["git", "log", "--oneline", "main"], remote, env).stdout.count("\n"), 1)
        run(["git", "reset", "-q", "--hard", "origin/main"], repo, env)
        put("kagi.md", KAGI["パスワード：のあと"])
        run(["git", "add", "kagi.md"], repo, env)
        run(["git", "commit", "-qm", "鍵"], repo, env)
        r = run(["git", "push"], repo, env)
        expect("パスワード入りの本物の git push も止まり、値は出ない", (r.returncode != 0, PW in r.stderr), (True, False))
        run(["git", "reset", "-q", "--hard", "origin/main"], repo, env)
        put("ok.md", PASSES["動画の長さ"])
        run(["git", "add", "ok.md"], repo, env)
        run(["git", "commit", "-qm", "ふつう"], repo, env)
        expect("ふつうの git push は通る", run(["git", "push"], repo, env).returncode, 0)
        put("a.md", STOPS["名前"])
        run(["git", "commit", "-qam", "x"], repo, env)
        run(["git", "push", "-q", "--no-verify"], repo, env)
        put("a.md", "消した")
        expect("前から入っていた名前を消す書き込みは通る", hook("git commit -am 直し && git push").returncode, 0)

        print("--- 一覧が無いとき")
        e2 = dict(env, KAKIKOMI_LIST=os.path.join(t, "nai.txt"))
        r = hook('git commit -m "ふつう"', e=e2)
        expect("止めずに、名前は調べていないと知らせる", (r.returncode, "名前は調べていない" in json.loads(r.stdout or "{}").get("systemMessage", "")), (0, True))
        expect("金額は一覧が無くても止まる", hook('git commit -m "%s"' % KIN, e=e2).returncode, 2)
        r = run([sys.executable, TOOL, "hook"], repo, env, "これは壊れた入力")
        expect("調べている途中でこけたら止まる", r.returncode, 2)

    print("\n%s" % ("ぜんぶ○" if not bad else "× %d 件: %s" % (len(bad), "、".join(bad))))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
