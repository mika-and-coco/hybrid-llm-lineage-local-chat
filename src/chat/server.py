"""チャット風の問い合わせ画面（1 ページ）。127.0.0.1:8765 に立つ。

    python -X utf8 -m src.chat.server [--port 8765]

GET  /      画面（HTML・CSS・JS をこのファイルに埋め込み。外の CDN は読まない）
POST /ask   {"question": "..."} → engine.ask の結果（JSON）
"""
import argparse
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import engine

HOST = "127.0.0.1"

# 利用例（実在の名前を使った質問）。画面のボタンになる
EXAMPLES = [
    ("影響調査", "DWH_LOAN_CONTRACT の CONTRACT_AMT を変更したら、どこに影響しますか？"),
    ("出どころ", "リスク管理債権ファイルの DOUBTFUL_AMT はどこから来ていますか？"),
    ("障害対応", "D06_010 が異常終了しました。何が作られなくなり、流し直しで気をつけることは？"),
    ("不備の照会", "パスワードや認証情報の扱いに関する指摘はありますか？"),
    ("引き継ぎ", "PRC_MRT_COLLECTION_LIST を引き継ぎます。役割と入出力を教えてください"),
    ("PR の判断", "PRC_DWH_LOAN_BALANCE と DWH_LOAN_BALANCE_DAILY の OVERDUE_AMT を変える PR です。マージの前に何を確かめるべきですか？"),
]

PAGE = """<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>情報系 DWH 問い合わせ（ローカル LLM）</title>
<style>
  :root { --bg:#f6f7f9; --fg:#1f2328; --muted:#656d76; --line:#d0d7de; --accent:#0969da; --me:#ddf4ff; --ai:#ffffff; }
  * { box-sizing: border-box; }
  body { margin:0; font-family: "Yu Gothic UI", "Meiryo", system-ui, sans-serif; background:var(--bg); color:var(--fg); }
  header { padding:12px 20px; border-bottom:1px solid var(--line); background:#fff; }
  header h1 { font-size:18px; margin:0; }
  header p { margin:4px 0 0; font-size:12px; color:var(--muted); }
  main { max-width: 960px; margin: 0 auto; padding: 16px 20px 160px; }
  .examples { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:16px; }
  .examples button { border:1px solid var(--line); background:#fff; border-radius:16px; padding:6px 12px; cursor:pointer; font-size:13px; }
  .examples button:hover { border-color:var(--accent); color:var(--accent); }
  .msg { border:1px solid var(--line); border-radius:8px; padding:12px 14px; margin:10px 0; white-space:pre-wrap; overflow-wrap:anywhere; line-height:1.6; }
  .me { background:var(--me); margin-left:15%; }
  .ai { background:var(--ai); margin-right:5%; }
  .meta { font-size:12px; color:var(--muted); margin-top:8px; white-space:normal; }
  .meta code { background:#f0f2f4; padding:1px 4px; border-radius:4px; }
  .names { margin-top:10px; border-top:1px dashed var(--line); padding-top:8px; font-size:13px; }
  .names-h { font-weight:bold; color:#1a7f37; margin-bottom:4px; }
  details { margin-top:8px; }
  details summary { cursor:pointer; font-size:13px; color:var(--accent); }
  details pre { background:#f6f8fa; border:1px solid var(--line); border-radius:6px; padding:8px; overflow:auto; max-height:420px; font-size:12px; white-space:pre-wrap; }
  form { position:sticky; bottom:0; left:0; right:0; background:#fff; border-top:1px solid var(--line); padding:12px 20px; }
  .row { max-width:960px; margin:0 auto; display:flex; gap:8px; }
  textarea { flex:1; height:64px; resize:vertical; font:inherit; padding:8px; border:1px solid var(--line); border-radius:6px; }
  form button { width:110px; background:var(--accent); color:#fff; border:none; border-radius:6px; font-size:15px; cursor:pointer; }
  form button:disabled { background:#8c959f; cursor:wait; }
</style>
</head>
<body>
<header>
  <h1>情報系 DWH 問い合わせ</h1>
  <p>解析済みの設計書・リネージ・指摘を道具で検索し、行内のローカル LLM が答えをまとめます。答えは検索結果だけにもとづきます（根拠は「検索結果」を開いて確かめてください）。</p>
</header>
<main>
  <div class="examples" id="examples"></div>
  <div id="log"></div>
</main>
<form id="f">
  <div class="row">
    <textarea id="q" placeholder="例: DWH_LOAN_CONTRACT の CONTRACT_AMT を変更したら、どこに影響しますか？"></textarea>
    <button id="send" type="submit">聞く</button>
  </div>
</form>
<script>
const EXAMPLES = __EXAMPLES__;
const TOOL_NAMES = {impact:"影響調査", origin:"出どころ", job_trouble:"障害対応", findings:"不備の照会", handover:"引き継ぎ", pr_review:"PR の判断"};
const log = document.getElementById("log");
const q = document.getElementById("q");
const send = document.getElementById("send");
const ex = document.getElementById("examples");
for (const [label, text] of EXAMPLES) {
  const b = document.createElement("button");
  b.type = "button"; b.textContent = label; b.title = text;
  b.onclick = () => { q.value = text; q.focus(); };
  ex.appendChild(b);
}
function add(cls, text) {
  const d = document.createElement("div");
  d.className = "msg " + cls; d.textContent = text; log.appendChild(d);
  window.scrollTo(0, document.body.scrollHeight); return d;
}
function sec(v) { return (v === undefined || v === null) ? "-" : Number(v).toFixed(1) + " 秒"; }
document.getElementById("f").addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = q.value.trim(); if (!text) return;
  add("me", text); q.value = ""; send.disabled = true;
  const wait = add("ai", "調べています…（最初の 1 回はモデルの読み込みで 1 分ほどかかります）");
  try {
    const r = await fetch("/ask", {method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify({question:text})});
    const j = await r.json();
    wait.textContent = (j.answer_llm !== undefined ? j.answer_llm : j.answer) || j.error || "(答えがありません)";
    if (j.answer_list) {
      const box = document.createElement("div"); box.className = "names";
      const h = document.createElement("div"); h.className = "names-h";
      h.textContent = "名前の一覧（検索結果からそのまま表示。LLM は通していません）";
      const body = document.createElement("div");
      // 一覧は Markdown の箇条書き。** で囲んだ見出しだけ太字にする（文字として入れるので、中身は解釈しない）
      j.answer_list.split(String.fromCharCode(10)).forEach(line => {
        const row = document.createElement("div");
        line.split("**").forEach((part, i) => {
          row.appendChild(i % 2 ? Object.assign(document.createElement("b"), {textContent: part}) : document.createTextNode(part));
        });
        body.appendChild(row);
      });
      box.append(h, body); wait.appendChild(box);
    }
    const t = j.timings || {};
    if (j.check_left && j.check_left.length) {
      const warn = document.createElement("div"); warn.className = "meta";
      warn.textContent = "機械の点検で合わなかった点（書き直しても残ったもの）: " + j.check_left.join(" / ");
      wait.appendChild(warn);
    }
    const meta = document.createElement("div"); meta.className = "meta";
    const tool = j.tool ? (TOOL_NAMES[j.tool] || j.tool) + "（" + j.tool + "）" : "-";
    let tok = "";
    for (const k of ["route", "answer"]) {
      const s = (j.llm || {})[k]; if (s) tok += ` ${k === "route" ? "振り分け" : "答え"} 入力 ${s.prompt_tokens}・出力 ${s.output_tokens} トークン`;
    }
    meta.innerHTML = "";
    meta.append("道具: ", Object.assign(document.createElement("code"), {textContent: tool}),
      "　対象: ", Object.assign(document.createElement("code"), {textContent: j.target || "-"}),
      j.skill ? "　スキル: " + j.skill : "",
      `　時間: 振り分け ${sec(t.route_s)}・検索 ${sec(t.tool_s)}・答え ${sec(t.answer_s)}・計 ${sec(t.total_s)}`,
      j.route_fallback ? "　（振り分けは語による代わり: " + j.route_fallback + "）" : "", tok);
    wait.appendChild(meta);
    if (j.result) {
      const det = document.createElement("details");
      const sm = document.createElement("summary"); sm.textContent = "根拠（検索結果）を開く";
      const pre = document.createElement("pre"); pre.textContent = JSON.stringify(j.result, null, 1);
      det.append(sm, pre); wait.appendChild(det);
    }
  } catch (err) {
    wait.textContent = "エラー: " + err;
  } finally {
    send.disabled = false; q.focus();
  }
});
q.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) document.getElementById("f").requestSubmit(); });
</script>
</body>
</html>
"""


def render_page():
    return PAGE.replace("__EXAMPLES__", json.dumps(EXAMPLES, ensure_ascii=False))


class Handler(BaseHTTPRequestHandler):
    eng = None
    lock = threading.Lock()  # ローカル LLM は 1 台なので、問い合わせは 1 つずつ流す

    def _send(self, code, body, ctype):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, render_page(), "text/html; charset=utf-8")
        elif self.path == "/examples":
            self._send(200, json.dumps(EXAMPLES, ensure_ascii=False), "application/json; charset=utf-8")
        else:
            self._send(404, "not found", "text/plain; charset=utf-8")

    def do_POST(self):
        if self.path != "/ask":
            self._send(404, "not found", "text/plain; charset=utf-8")
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            req = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            question = str(req.get("question", "")).strip()
            if not question:
                self._send(400, json.dumps({"error": "question が空です"}, ensure_ascii=False),
                           "application/json; charset=utf-8")
                return
            with Handler.lock:
                if Handler.eng is None:
                    # スキル（skills/<名前>/SKILL.md）を使う。CHAT_SKILLS=0 で、スキルなしの答え方に戻せる
                    from . import skills
                    use = os.environ.get("CHAT_SKILLS", "1") != "0"
                    Handler.eng = engine.Engine(skills=skills.load_all() if use else None)
                res = Handler.eng.ask(question)
            self._send(200, json.dumps(res, ensure_ascii=False), "application/json; charset=utf-8")
        except Exception as e:  # 画面にはエラーの種類だけ返す
            self._send(500, json.dumps({"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False),
                       "application/json; charset=utf-8")

    def log_message(self, fmt, *args):
        sys.stderr.write("[server] " + (fmt % args) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="問い合わせ画面")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args(argv)
    srv = ThreadingHTTPServer((HOST, a.port), Handler)
    print(f"http://{HOST}:{a.port}/ で待っています（止めるときは Ctrl+C）", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
