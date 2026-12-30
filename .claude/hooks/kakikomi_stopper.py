#!/usr/bin/env python3
"""書き込みストッパー：家計の金額・口座・家族の名前・パスワードや鍵を GitHub に送る前に止める。

入口は2つ（中身の調べ方は同じ）
  hook      Claude Code の PreToolUse から呼ばれる（.claude/settings.json）
  pre-push  git push の直前に git から呼ばれる（.githooks/pre-push）

止めたい言葉の一覧は GitHub に置かない（このファイルにも本物は書かない）。
くわしくは sandbox の 書き込みストッパー.md。Python の標準機能だけで動く。
7つのリポに同じファイルを置く（直すときは全部同じに）。リポごとの違いは、となりの kakikomi_jogai.txt に書く。
"""
import json
import os
import re
import shlex
import subprocess
import sys
import unicodedata

# 上から順に探す。KAKIKOMI_LIST を決めてあるときは、そこだけを見る
LIST_PLACES = [os.environ["KAKIKOMI_LIST"]] if os.environ.get("KAKIKOMI_LIST") else [
    "/mnt/project-files/書き込みストッパー/止める言葉.txt",  # Duet の置き場
    os.path.expanduser("~/.claude/kakikomi_list.txt"),       # PC
]

# ---- 決まり2：口座の形 ----
KOUZA = re.compile(
    r"(口座番号|普通預金|当座預金|普通口座|口座|\(普\)|普通)[^0-9\n]{0,12}[0-9]{7}(?![0-9,.])"
    r"|記号[^0-9\n]{0,4}[0-9]{5}[^0-9\n]{0,12}番号[^0-9\n]{0,4}[0-9]{6,8}(?![0-9])"
)

# ---- 決まり3：家計の言葉のすぐ近くに金額（1,000円から） ----
# 会社の決算で使う言葉（純資産・借入金など）と「億円」は、株のメモで正しく使うので入れない
KAKEI = (r"(?:貯金|貯蓄額|貯蓄残高|(?<!当座)預金|残高|手取り|(?<!平均)年収|月収|給料|給与|賞与|ボーナス"
         r"|生活費|食費|光熱費|教育費|世帯収入|総資産|金融資産|手持ちの現金|住宅ローン"
         # 家計簿の費目。収入・所得・予算・時給・家賃は、制度の説明や仕事の話でも使うので入れない
         r"|特別費(?!用)|固定費|変動費|予備費|外食代|日用品[費代]|住居費|通信費|(?:スマホ|携帯|電気|ガス|水道|灯油|ガソリン|車検|サブスク)[代費]"
         r"|水道料金|保険料(?!控除)|医療費(?!控除)|交際費|娯楽費|趣味・?娯楽|被服費|美容費|学費|習い事|給食費|旅行(?:費(?!用)|資金)|帰省費(?!用)"
         r"|固定資産税|冠婚葬祭|使途不明金|小遣い|仕送り|残業代|教育資金|積立(?!投資枠|枠)|余剰資金|代表口座|生活防衛資金)")
KINGAKU = (r"(?:¥\s?[0-9]{1,3}(?:,[0-9]{3})+|¥\s?[0-9]{4,}"
           r"|[0-9]{1,3}(?:,[0-9]{3})+\s?円|[0-9]{4,}\s?円"
           r"|[0-9][0-9,]*(?:\.[0-9]+)?\s?[万千]\s?円"
           r"|[0-9][0-9,]*(?:\.[0-9]+)?\s?万(?![0-9人回件字文再個歩トtT]))")
# 「○万円以下」「○円まで」のような制度の線は家計ではない
SEIDO = r"(?![0-9,]|\s?円?\s?(?:以下|以上|未満|超|まで|の壁|控除|を超え))"
KAKEI_KINGAKU = re.compile(KAKEI + r"(?:(?!上限|下限)[^\n。]){0,16}?" + KINGAKU + SEIDO)

# ---- 決まり4：パスワード・鍵。一覧は作らず、書き方の形で見つける ----
# 見ただけで鍵と分かる形
KAGI_KATACHI = [(k, re.compile(r"(?<![A-Za-z0-9])(?:" + r + ")")) for k, r in (
    ("AWS", r"(?:AKIA|ASIA)[0-9A-Z]{16}(?![0-9A-Za-z])"),
    ("GitHub", r"gh[pousr]_[0-9A-Za-z]{30,}|github_pat_[0-9A-Za-z_]{40,}"),
    ("GitLab", r"glpat-[0-9A-Za-z_-]{20,}"),
    ("AI", r"sk-(?=[A-Za-z_-]*[0-9])(?:ant-|proj-)?[0-9A-Za-z_-]{24,}"),
    ("Google", r"AIza[0-9A-Za-z_-]{35}"),
    ("GoogleOAuth", r"GOCSPX-[0-9A-Za-z_-]{20,}|ya29\.[0-9A-Za-z_-]{20,}|1//0[0-9A-Za-z_-]{30,}"),
    ("Slack", r"xox[abeoprs]-[0-9A-Za-z-]{20,}|hooks\.slack\.com/services/T[0-9A-Z]+/B[0-9A-Z]+/[0-9A-Za-z]{16,}"),
    ("Discord", r"discord(?:app)?\.com/api/webhooks/[0-9]{15,}/[0-9A-Za-z_-]{40,}"),
    ("Stripe", r"(?:sk|rk)_live_[0-9A-Za-z]{16,}|whsec_[0-9A-Za-z+/]{24,}"),
    ("Netlify", r"nfp_[0-9A-Za-z]{30,}"),
    ("npm", r"npm_[0-9A-Za-z]{36}"),
    ("JWT", r"eyJ[0-9A-Za-z_-]{10,}\.eyJ[0-9A-Za-z_-]{10,}\.[0-9A-Za-z_-]{10,}"),
)]
HIMITSU_KAGI = re.compile(r"-----BEGIN (?:[A-Z0-9]+ ){0,3}PRIVATE KEY(?: BLOCK)?-----")
URL_PASS = re.compile(r"[a-z][a-z0-9+.-]*://[^\s/:@\"'<>]*:([^\s/@\"'<>]{4,})@", re.I)
BEARER = re.compile(r"\b(?:Bearer|Basic)\s+([0-9A-Za-z._~+/=-]{16,})")
# 「パスワード：」「token=」などの、すぐ後ろの値
P_KOTOBA = (r"パスワード|パスコード|パスフレーズ|暗証番号|合言葉|あいことば|暗証コード"
            r"|password|passwd|passphrase|passcode|(?<![a-z])(?:pwd|pass|pw)|(?<![a-z])pin(?:_?code)?")
K_KOTOBA = (r"(?:api|アクセス|シークレット|秘密の?)\s?キー|秘密鍵|(?:アクセス)?トークン|シークレット"
            r"|api[_-]?key|access[_-]?key(?:[_-]?id)?|secret(?:[_-]?(?:access[_-]?)?key)?|token|private[_-]?key|credential")
ATAI = re.compile(
    r"(?:(?P<p>" + P_KOTOBA + r")|(?P<k>" + K_KOTOBA + r"))"
    r"[\"'`*」』_]{0,3}\s?(?:\([^()\n]{0,20}\))?[\"'`*]{0,2}\s*"
    r"(?P<tsunagi>:=|=>|[:=|]|は、?|「)[\s*「`]*"
    r"(?P<atai>(?P<q>[\"'])(?P<naka>[^\"'\n]*)(?P=q)|[\x21-\x7e]+)", re.I)
MIHON = re.compile(  # 値ではなく、見本・空・置き場所の書き方
    r"^(.)\1*$|example|sample|dummy|placeholder|your[_-]|change_?me|^[<${]|\$\{|\{\{|^%\w+%$"
    r"|\.\.\.|\*{3}|x{4,}|environ|getenv|process\.env|secrets\.|^https?:|^~?/[\w.-]+/|^#"
    r"|^(?:1password|bitwarden|lastpass)|^\d{1,4}[-/.]\d{1,2}(?:[-/.]\d{1,2})?$", re.I)
FUTSU = set("password passcode required optional hidden visible invalid incorrect missing string number boolean "
            "undefined current-password new-password one-time-code submit button default disabled enabled".split())


def kagi_hit(t, okkey=()):
    """パスワードや鍵の値らしいものがあるか（値は返さない）"""
    if HIMITSU_KAGI.search(t):
        return True
    for name, r in KAGI_KATACHI:
        if name in okkey:
            t = r.sub("＿", t)
        elif r.search(t):
            return True
    for r in (URL_PASS, BEARER):
        for m in r.finditer(t):
            if not MIHON.search(m.group(1)) and (r is URL_PASS or re.search(r"[0-9]", m.group(1))):
                return True
    for m in ATAI.finditer(t):
        quoted = m.group("q") is not None
        v = m.group("naka") if quoted else re.split(r"[\s|,;`」<}]", m.group("atai"))[0].strip("\"'`*)")
        if not v or re.search(r"\s", v) or not v.isascii() or MIHON.search(v) or v.lower() in FUTSU:
            continue
        suji, moji = re.search(r"[0-9]", v), re.search(r"[A-Za-z]", v)
        if m.group("p"):
            if v.isdigit():  # 番号だけ。「8文字以上」「2026年」などは値ではない
                ato = t[m.end():].lstrip()[:1]
                hit = len(v) >= 4 and not re.match(r"[年月日時分桁文字回件円人個秒]", ato)
            elif quoted:     # コードや設定に、そのまま書いた文字
                hit = len(v) >= 6
            else:            # 関数や変数の名前（form.pass1 や getPin() など）は値ではない
                hit = len(v) >= 6 and suji and moji and not re.search(r"[()\[\]]|^[A-Za-z_]\w*\.[A-Za-z_]", v) \
                    and not re.match(r"\s?の", t[m.end():])  # 「合言葉は SHA-256 の要約で」のような説明
        else:                # 鍵・トークンは長い（AI の「2.5万トークン」などと分けるため）
            hit = len(v) >= 16 and suji and moji and re.fullmatch(r"[0-9A-Za-z_+/=.~-]+", v) \
                and not re.search(r"^[A-Za-z_]\w*\.[A-Za-z_]\w*$", v)
        if hit:
            return True
    return False


# ---- リポごとの「見ない」（kakikomi_jogai.txt）。名前と口座は、どこでも必ず見る ----
KINGAKU_NAI, KOTOBA_NAI, KAGI_OK = [], [], []


def load_jogai():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kakikomi_jogai.txt")
    if os.path.isfile(p):
        with open(p, encoding="utf-8-sig") as f:
            for line in f:
                m = re.match(r"\s*(金額を見ない場所|金額の言葉から外す|公開してよい鍵)\s*[:：]\s*(.+?)\s*$", line)
                if m:
                    kind, v = m.groups()
                    if kind == "金額を見ない場所":
                        KINGAKU_NAI.append(v)
                    elif kind == "金額の言葉から外す":
                        KOTOBA_NAI.append(norm(v))
                    else:
                        KAGI_OK.append(tuple(v.rsplit(None, 1)))  # (ファイル, 鍵の種類)


def norm(s):
    """全角の数字・記号を半角にそろえる"""
    return unicodedata.normalize("NFKC", s)


def load_list():
    """(止める言葉, 除く言葉, 見つかった場所)"""
    for p in LIST_PLACES:
        if os.path.isfile(p):
            stop, skip = [], []
            with open(p, encoding="utf-8-sig") as f:
                for line in f:
                    m = re.match(r"\s*(名前|口座|止める|除く)\s*[:：]\s*(.+?)\s*$", line)
                    if m:
                        kind, w = m.group(1), norm(m.group(2))
                        (skip if kind == "除く" else stop).append((kind, w))
            if stop:
                return stop, [w for _, w in skip], p
    return [], [], None


STOP, SKIP, LIST_AT = [], [], None


def check_text(text, name=""):
    """1行ぶんを調べて、当たった決まりの名前を返す（当たった言葉そのものは返さない）。name はファイルの場所"""
    t = norm(text)
    for w in SKIP:
        t = t.replace(w, "＿")
    out = []
    low = t.lower()
    for kind, w in STOP:
        if w.lower() in low:
            label = {"名前": "家族の名前", "口座": "口座"}.get(kind, "止める言葉")
            if label not in out:
                out.append(label)
    if KOUZA.search(t) and "口座" not in out:
        out.append("口座")
    if not (name and name.startswith(tuple(KINGAKU_NAI))):
        tk = t
        for w in KOTOBA_NAI:
            tk = tk.replace(w, "＿")
        if KAKEI_KINGAKU.search(tk):
            out.append("家計の金額")
    if kagi_hit(t, [k for f, k in KAGI_OK if f == name]):
        out.append("パスワードや鍵")
    return out


def git(d, *args, stdin=None):
    r = subprocess.run(["git", "-C", d, "-c", "core.quotepath=false", *args],
                       input=stdin, capture_output=True, timeout=50)
    if r.returncode:
        raise RuntimeError("git %s: %s" % (args[0], r.stderr.decode("utf-8", "replace")[:200]))
    return r.stdout.decode("utf-8", "replace")


DIFF = ["--no-color", "--no-ext-diff", "--no-textconv", "-U0", "-M", "--diff-filter=ACMRT"]


def scan_diff(text, hits, where=""):
    """差分の「足した行」とファイル名だけを見る"""
    name, num, in_hunk = "?", 0, False
    for line in text.split("\n"):
        if line.startswith("diff --git "):
            in_hunk = False
        elif not in_hunk and line.startswith("+++ "):
            name = line[4:].rstrip("\t\r").strip('"')
            name = name[2:] if name.startswith("b/") else name
            for k in check_text(name):
                hits.append((where + "ファイル名", 0, k))
        elif not in_hunk and line.startswith("rename to "):
            for k in check_text(line[10:]):
                hits.append((where + "ファイル名", 0, k))
        elif line.startswith("@@"):
            in_hunk = True
            m = re.search(r"\+(\d+)", line)
            num = int(m.group(1)) if m else 0
        elif in_hunk and line.startswith("+"):
            for k in check_text(line[1:], name):
                hits.append((where + name, num, k))
            num += 1


def scan_plain(text, hits, where):
    for i, line in enumerate(text.split("\n"), 1):
        for k in check_text(line, where):
            hits.append((where, i, k))


def scan_commits(d, revs, hits):
    """まだ GitHub に無いコミットの、足した行とコミット文"""
    for sha in git(d, "rev-list", *revs, "--not", "--remotes").split():
        scan_plain(git(d, "log", "-1", "--format=%B", sha), hits, "コミット文 " + sha[:7])
        scan_diff(git(d, "show", "--format=", "--root", *DIFF, sha), hits, sha[:7] + " の ")


# ---------- Claude Code から ----------
GIT_CMD = re.compile(r"\bgit\b(?:\s+-[cC]\s+(?:\"[^\"]*\"|'[^']*'|\S+)|\s+--?[\w-]+(?:=\S+)?)*\s+(commit|push)\b")
GH_API = re.compile(r"\bgh\s+api\b")
GH_API_WRITE = re.compile(r"(?:-X|--method)[\s=]*[\"']?(?:POST|PUT|PATCH)|\s-[fF]\s|\s--(?:raw-)?field\b|\s--input\b", re.I)
GH_WRITE = re.compile(r"\bgh\s+(?:pr|issue|gist|release|repo)\s+(?:create|edit|comment|review)\b")
ARG = r"(\"[^\"]*\"|'[^']*'|[^\s;&|)]+)"


def unq(s):
    return os.path.expanduser(os.path.expandvars(s.strip("\"'")))


def repos(cmd, cwd):
    """命令の中の cd と git -C から、対象になりそうなリポを拾う"""
    dirs, base = [cwd], cwd
    for m in re.finditer(r"(?:^|[;&|(\n])\s*cd\s+" + ARG, cmd):
        base = os.path.normpath(os.path.join(base, unq(m.group(1))))
        dirs.append(base)
    for m in re.finditer(r"\bgit\s+-C\s+" + ARG, cmd):
        dirs += [os.path.normpath(os.path.join(b, unq(m.group(1)))) for b in list(dirs)]
    out = []
    for d in dirs:
        if os.path.isdir(d):
            try:
                top = git(d, "rev-parse", "--show-toplevel").strip()
            except (RuntimeError, OSError):
                continue
            if (top, d) not in out:
                out.append((top, d))
    return out


def added_paths(cmd):
    """git add の相手。全部なら None、add が無ければ []"""
    paths = []
    if re.search(r"\bcommit\b[^\n;&|]*\s(?:-[b-z]*a[a-z]*\b|--all\b)", cmd):
        return None
    for m in re.finditer(r"\bgit\b[^\n;&|]*?\sadd\s+([^\n;&|]+)", cmd):
        try:
            args = shlex.split(m.group(1))
        except ValueError:
            return None
        if any(a in ("-A", "--all", ".", "-u", "--update") or "$" in a for a in args):
            return None
        paths += [a for a in args if not a.startswith("-")]
    return paths


def scan_worktree(d, paths, hits):
    spec = ["--", *paths] if paths is not None else ["--", ":/"]
    try:
        git(d, "rev-parse", "--verify", "-q", "HEAD")
        head = "HEAD"
    except RuntimeError:
        head = git(d, "hash-object", "-t", "tree", "--stdin", stdin=b"").strip()
    scan_diff(git(d, "diff", *DIFF, head, *spec), hits)
    top = git(d, "rev-parse", "--show-toplevel").strip()
    for f in git(d, "ls-files", "-o", "--exclude-standard", "--full-name", "-z", *spec).split("\0"):
        if not f:
            continue
        for k in check_text(f):
            hits.append(("ファイル名", 0, k))
        p = os.path.join(top, f)
        if os.path.isfile(p) and os.path.getsize(p) < 20_000_000:
            with open(p, "rb") as fh:
                b = fh.read()
            if b"\0" not in b[:8000]:
                scan_plain(b.decode("utf-8", "replace"), hits, f)


def scan_command(cmd, cwd):
    """GitHub への書き込みの命令なら調べる。(当たり, 調べたか, リポが分からなかったか)"""
    hits = []
    verbs = {m.group(1) for m in GIT_CMD.finditer(cmd)}
    api = bool(GH_WRITE.search(cmd) or (GH_API.search(cmd) and GH_API_WRITE.search(cmd)))
    if not verbs and not api:
        return hits, False, False
    scan_plain(cmd, hits, "命令の文（コミット文・本文など）")
    # 本文を別のファイルで渡しているとき
    for m in re.finditer(r"(?:--input|--body-file|--file|\s-F)[\s=]+" + ARG + r"|=@" + ARG, cmd):
        p = os.path.join(cwd, unq(next(g for g in m.groups() if g)))
        if os.path.isfile(p) and os.path.getsize(p) < 20_000_000:
            with open(p, "rb") as fh:
                scan_plain(fh.read().decode("utf-8", "replace"), hits, os.path.basename(p))
    found = repos(cmd, cwd) if verbs else []
    for top, d in found:
        if "commit" in verbs:
            scan_diff(git(d, "diff", "--cached", *DIFF), hits)
            paths = added_paths(cmd)
            if paths is None or paths:
                scan_worktree(d, paths, hits)
        if "push" in verbs:
            revs = []
            for r in ["HEAD"] + re.findall(r"[\w./-]+", " ".join(re.findall(r"\bpush\b([^\n;&|]*)", cmd))):
                if not r.startswith("-"):
                    try:
                        revs.append(git(d, "rev-parse", "--verify", "-q", r + "^{commit}").strip())
                    except RuntimeError:
                        pass
            if revs:
                scan_commits(d, sorted(set(revs)), hits)
    return hits, True, bool(verbs) and not found


def message(hits):
    seen, lines = set(), []
    for where, n, k in hits:
        key = (where, n, k)
        if key not in seen:
            seen.add(key)
            lines.append("・%s%s … %s" % (where, " %d行目" % n if n else "", k))
    more = "\n・ほか %d か所" % (len(lines) - 15) if len(lines) > 15 else ""
    return ("🛑 書き込みストッパー：GitHub に書かない決まりのものが入っているので止めた。\n"
            + "\n".join(lines[:15]) + more +
            "\n→ その行をぼかすか消してからやり直す。もうコミットしていたら、送る前にコミットも作り直す。"
            "\n→ 本物のパスワードや鍵だったら、値をどこにも書き写さず、場所だけ がっき〜に伝える。"
            "\n→ まちがって止まったと思ったら、止まった場所と種類だけを伝えて がっき〜に聞く"
            "（自分で一覧を変えたり、--no-verify などで通したりしない）。")


NO_LIST = ("⚠ 書き込みストッパー：止める言葉の一覧がここには無いので、名前は調べていない"
           "（口座の形・家計の金額・パスワードや鍵の形だけ調べた）。家族の名前が入っていないか自分で確かめて。")


def out(s):
    sys.stderr.buffer.write((s + "\n").encode("utf-8"))
    sys.stderr.buffer.flush()


def run_hook():
    data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    ti = data.get("tool_input") or {}
    cwd = data.get("cwd") or os.getcwd()
    tool = data.get("tool_name", "")
    lost = False
    if tool in ("Bash", "PowerShell"):
        hits, looked, lost = scan_command(ti.get("command", ""), cwd)
    else:
        # GitHub の連携（MCP）。読むだけの道具は見ない
        hits = []
        looked = not re.search(r"__(get|list|search|read)", tool)
        if looked:
            def walk(v):
                if isinstance(v, str):
                    scan_plain(v, hits, "GitHub の連携で送る文")
                elif isinstance(v, dict):
                    [walk(x) for x in v.values()]
                elif isinstance(v, list):
                    [walk(x) for x in v]
            walk(ti)
    if hits:
        out(message(hits))
        return 2
    notes = []
    if looked and not LIST_AT:
        notes.append(NO_LIST)
    if lost:
        notes.append("⚠ 書き込みストッパー：どのリポの書き込みか分からず、ファイルの中身は調べていない。")
    if notes:
        s = "\n".join(notes)
        sys.stdout.write(json.dumps({"systemMessage": s, "hookSpecificOutput": {
            "hookEventName": "PreToolUse", "additionalContext": s}}))
    return 0


def run_pre_push():
    hits, revs = [], []
    for line in sys.stdin.read().split("\n"):
        f = line.split()
        if len(f) == 4 and set(f[1]) != {"0"}:
            revs.append(f[1])
            for k in check_text(f[2]):
                hits.append(("ブランチの名前", 0, k))
    if revs:
        scan_commits(os.getcwd(), revs, hits)
    if hits:
        out(message(hits))
        return 1
    if revs and not LIST_AT:
        out(NO_LIST)
    return 0


def main():
    global STOP, SKIP, LIST_AT
    mode = sys.argv[1] if len(sys.argv) > 1 else "hook"
    try:
        STOP, SKIP, LIST_AT = load_list()
        load_jogai()
        return run_pre_push() if mode == "pre-push" else run_hook()
    except Exception as e:  # 調べている途中で失敗したら、送らずに止める
        out("🛑 書き込みストッパー：調べている途中で失敗したので止めた（%s）。がっき〜に知らせて。" % type(e).__name__)
        return 1 if mode == "pre-push" else 2


if __name__ == "__main__":
    sys.exit(main())
