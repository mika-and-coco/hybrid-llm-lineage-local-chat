"""ローカルの LLM（Ollama）の呼び出し。

- 接続先は環境変数 OLLAMA_URL（既定 http://127.0.0.1:11435。別の PC の Ollama に SSH の転送でつないである）。
- 接続先がこの PC 自身（127.0.0.1 / localhost / ::1）でなければ、送らずに例外にする（外へ出さない守り）。
- 呼び出しごとに runs/chat/llm_calls.jsonl に 1 行書く（時刻・接続先のホスト・モデル・トークン数・時間）。
"""
import datetime
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOG_DIR = os.path.join(ROOT, "runs", "chat")
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


class NotLocalError(RuntimeError):
    """接続先がこの PC 自身でないときの例外（送る前に止める）。"""


class LLMError(RuntimeError):
    """Ollama の呼び出しに失敗したときの例外。"""


def check_local(url):
    """URL のホストがこの PC 自身かを確かめ、ホスト名を返す。違えば NotLocalError。"""
    p = urllib.parse.urlparse(url)
    host = (p.hostname or "").lower()
    if p.scheme not in ("http", "https") or host not in LOCAL_HOSTS:
        raise NotLocalError(f"接続先がこの PC 自身ではないので送りません: {p.scheme}://{host}")
    return host


def _ns_to_s(v):
    return round((v or 0) / 1e9, 3)


class OllamaLLM:
    """Ollama の /api/chat を呼ぶ。engine からは chat(messages, schema=None) だけを使う。"""

    def __init__(self, url=None, model=None, num_ctx=None, keep_alive="60m", timeout=600, log_path=None):
        self.url = (url or os.environ.get("OLLAMA_URL") or "http://127.0.0.1:11435").rstrip("/")
        self.host = check_local(self.url)  # 作るときにも確かめる
        self.model = model or os.environ.get("OLLAMA_MODEL") or "gemma4:12b-it-qat"
        self.num_ctx = int(num_ctx or os.environ.get("OLLAMA_NUM_CTX") or 8192)
        self.keep_alive = keep_alive
        self.timeout = timeout
        self.log_path = log_path or os.path.join(LOG_DIR, "llm_calls.jsonl")

    def chat(self, messages, schema=None, purpose="", num_predict=None):
        """messages を送り、(返答の文字列, 計測の dict) を返す。schema を渡すと JSON で返させる。"""
        host = check_local(self.url)  # 送る直前にも確かめる（url を後から書き換えられても外へ出さない）
        body = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "think": False,
            "keep_alive": self.keep_alive,
            "options": {"temperature": 0, "num_ctx": self.num_ctx},
        }
        if num_predict:
            body["options"]["num_predict"] = num_predict
        if schema is not None:
            body["format"] = schema
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(self.url + "/api/chat", data=data,
                                     headers={"Content-Type": "application/json"})
        t0 = time.time()
        err = ""
        resp = {}
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                resp = json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as e:
            err = f"{type(e).__name__}: {e}"
        wall = round(time.time() - t0, 3)
        stats = {
            "time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "host": host,
            "model": self.model,
            "purpose": purpose,
            "num_ctx": self.num_ctx,
            "prompt_tokens": resp.get("prompt_eval_count"),
            "output_tokens": resp.get("eval_count"),
            "load_s": _ns_to_s(resp.get("load_duration")),
            "prompt_s": _ns_to_s(resp.get("prompt_eval_duration")),
            "gen_s": _ns_to_s(resp.get("eval_duration")),
            "total_s": _ns_to_s(resp.get("total_duration")),
            "wall_s": wall,
            "error": err,
        }
        self._log(stats)
        if err:
            raise LLMError(err)
        return resp.get("message", {}).get("content", ""), stats

    def _log(self, stats):
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(stats, ensure_ascii=False) + "\n")
