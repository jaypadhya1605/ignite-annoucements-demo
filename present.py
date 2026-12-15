"""Serve the Ignite PowerPoint blocks and their fixed, synthetic Azure exercises."""

import base64
import hashlib
import json
import os
import re
import subprocess
import tempfile
import webbrowser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import perf_counter
from xml.dom.minidom import parseString
from zipfile import ZipFile

DECK = Path(__file__).resolve().with_name("Ignite-2026-Foundry.pptx")
CONFIG = DECK.with_name("demo.local.json")
SETTINGS = None
if CONFIG.is_file():
    SETTINGS = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
    if not isinstance(SETTINGS, dict) or not SETTINGS:
        raise ValueError("demo.local.json must contain a JSON object with your Azure settings.")

CALL = "I moved and lost my ID card. Can I use a digital card today, and when will a replacement arrive?"
SECTIONS = ("opening", "models", "decisions", "development", "clarify", "router",
            "audio", "knowledge", "agent", "improve", "evidence", "tuning", "pilot")
MESSAGES = {
    "paper": "Did the paperwork from my last visit go through?",
    "card": "I lost my member ID card. Can you mail me a new one?",
    "letter": "I got a letter and I am not sure what to do next.",
    "claim": "Has the claim I submitted been processed?",
}
QUESTION = {
    "type": "choice",
    "instructions": ("Which member services queue should read this message? Select one. "
                     "Use review for vague messages, multiple issues or anything outside the two queues."),
    "criteria": {
        "card": "Replace or locate a member ID card",
        "claim": "Check whether a submitted claim was received or processed",
        "review": "Unclear, more than one issue, or another topic",
    },
}


def setting(key):
    value = SETTINGS.get(key) if SETTINGS else None
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", value):
        raise RuntimeError(f"Set {key} in demo.local.json and restart, or choose Replay.")
    return value


def account():
    return f"https://{setting('account')}.services.ai.azure.com"


def project_endpoint():
    return f"{account()}/api/projects/{setting('project')}"


def project():
    return project_endpoint() + "/openai/v1"


@lru_cache
def token_provider(resource):
    from azure.identity import AzureCliCredential, get_bearer_token_provider
    return get_bearer_token_provider(AzureCliCredential(subscription=setting("subscription")),
                                     f"https://{resource}/.default")


def azure(url, body=None, *, files=None, resource="cognitiveservices.azure.com", jsonl=False):
    try:
        import requests
        from azure.core.exceptions import ClientAuthenticationError
        from azure.identity import CredentialUnavailableError
    except ImportError as exc:
        raise RuntimeError("Live mode needs azure-identity and requests. Choose Replay.") from exc
    try:
        token = token_provider(resource)()
        r = requests.request("POST" if body is not None or files else "GET", url,
                             headers={"Authorization": "Bearer " + token},
                             json=body, files=files, timeout=(6, 40), allow_redirects=False)
    except (ClientAuthenticationError, CredentialUnavailableError) as exc:
        raise RuntimeError("Check Azure CLI sign-in for the demo subscription or choose Replay.") from exc
    except requests.RequestException as exc:
        raise RuntimeError("Could not reach Azure. Check the connection or choose Replay.") from exc
    if not 200 <= r.status_code < 300:
        detail = "Wait a minute and retry." if r.status_code == 429 else "Check access or choose Replay."
        raise RuntimeError(f"Azure returned {r.status_code}. {detail}")
    if jsonl:
        return [json.loads(line) for line in r.content.splitlines() if line.strip()]
    return json.loads(r.content)


def decision(case):
    # Only these fictional prompts ever leave the machine. The browser sends a case ID.
    answer = azure(account() + "/providers/microsoft/v1/systemone", {
        "model": setting("decision"), "state": MESSAGES[case], "questions": {"queue": QUESTION}
    })["answers"]["queue"]
    scores = answer["probabilities"]
    if (answer["type"] != "choice" or scores.keys() != QUESTION["criteria"].keys()
            or not all(0 <= value <= 1 for value in scores.values())
            or abs(sum(scores.values()) - 1) > 0.001
            or answer["choice"] not in scores):
        raise ValueError("Unexpected decision response")
    return {"choice": answer["choice"], "probabilities": scores}


def quota():
    url = (f"https://management.azure.com/subscriptions/{setting('subscription')}/providers/"
           f"Microsoft.CognitiveServices/locations/{setting('region')}/managedComputeUsages"
           "?api-version=2026-11-15-preview")
    remaining = {}
    for row in azure(url, resource="management.azure.com")["value"]:
        if row["name"]["value"] == "ManagedCompute.Global.H100_80GB":
            scope = "global"
        elif row["name"]["value"] == "ManagedCompute.DataZone.H100_80GB" and row["scopeId"] == "US":
            scope = "us"
        else:
            continue
        remaining[scope] = row["limit"] - row["currentValue"]
    if remaining.keys() != {"global", "us"}:
        raise ValueError("Missing quota data")
    return remaining


def completion(prompt, *, thinking=False):
    endpoint = (account() + "/mai/v1" if thinking else
                f"https://{setting('account')}.openai.azure.com/openai/v1")
    body = {"model": setting("thinking") if thinking else "auto",
            "messages": [{"role": "user", "content": prompt}], "max_completion_tokens": 900}
    start = perf_counter()
    result = azure(endpoint + "/chat/completions", body)
    choice = result["choices"][0]
    if choice["finish_reason"] != "stop" or not choice["message"]["content"].strip():
        raise RuntimeError("The reply was incomplete. Retry or choose Replay.")
    return {"model": result["model"], "answer": choice["message"]["content"].strip(),
            "tokens": result["usage"]["total_tokens"], "ms": round(1000 * (perf_counter() - start))}


def clarify():
    score = decision("paper")
    reply = completion(f"A member asks: {MESSAGES['paper']} Ask whether they mean a claim or another "
                       "form. One neutral question under 16 words. Do not ask for personal details. "
                       "Return the question only.", thinking=True)
    return {"decision": score, "draft": reply}


def router():
    prompts = [
        "Reply in plain text with a title of at most four words: " + MESSAGES["card"],
        "Example rules: after a move, confirm the mailing address before a card request. A digital "
        "card is available now. Allow 7 business days after mailing. A member moved and needs an ID "
        "today. In 30 words or fewer, put the steps in order, distinguish immediate access from "
        "delivery and avoid promises. Reply in plain text.",
    ]
    with ThreadPoolExecutor(2) as pool:
        return list(pool.map(completion, prompts))


def transcribe():
    # Only the embedded, reviewed synthetic recording may be sent to Speech.
    match = re.search(r'src="data:audio/mpeg;base64,([^"]+)"', slides["/7"])
    if not match:
        raise ValueError("Missing recording")
    clip = base64.b64decode(match[1], validate=True)
    if hashlib.sha256(clip).hexdigest() != "676c748e92af7327b2bf4ccd86e84af28ab322c13059b4fd900e5a20f361f674":
        raise RuntimeError("The embedded call has changed. Only the original synthetic clip is allowed.")
    spec = {"enhancedMode": {"enabled": True, "model": "MAI-Transcribe-2"}}
    url = (f"https://{setting('speech')}.cognitiveservices.azure.com/"
           "speechtotext/transcriptions:transcribe?api-version=2025-10-15")
    result = azure(url, files={"audio": ("sample.mp3", clip, "audio/mpeg"),
                               "definition": (None, json.dumps(spec))})
    text = " ".join(part["text"] for part in result["combinedPhrases"]).strip()
    if not text:
        raise RuntimeError("Speech returned no transcript. Retry or choose Replay.")
    return {"text": text, "ms": result["durationMilliseconds"]}


def knowledge(question=CALL):
    url = (f"https://{setting('search')}.search.windows.net/knowledgebases/"
           f"{setting('knowledge_base')}/retrieve?api-version=2026-10-01")
    source = setting("knowledge_source")
    result = azure(url, {
        "intents": [{"type": "semantic", "search": question}],
        "retrievalReasoningEffort": {"kind": "minimal"}, "outputMode": "extractiveData",
        "includeActivity": True, "knowledgeSourceParams": [{
            "kind": "searchIndex", "knowledgeSourceName": source, "includeReferences": True,
            "includeReferenceSourceData": True, "failOnError": True,
        }],
    }, resource="search.azure.com")
    docs = {ref["docKey"]: {k: ref["sourceData"][k] for k in ("id", "title", "text")}
            for ref in result["references"]}
    if set(docs) != {"A", "B"} or not all(docs[k]["id"] == k and docs[k]["text"] for k in docs):
        raise RuntimeError("Expected both fictional sources. Check the knowledge base or choose Replay.")
    activity = [a for a in result["activity"] if a.get("knowledgeSourceName") == source]
    if not activity:
        raise ValueError("No Search activity")
    return {"docs": [docs["A"], docs["B"]], "ms": sum(a["elapsedMs"] for a in activity)}


def draft(version, docs, question=CALL):
    text = "\n".join(f"[{d['id']}] {d['text']}" for d in docs)
    name = setting("agent")
    body = {"agent_reference": {"type": "agent_reference", "name": name, "version": version},
            "input": f"Member: {question}\nExcerpts:\n{text}" if docs else question}
    result = azure(project() + "/responses", body, resource="ai.azure.com")
    ref = result["agent_reference"]
    answer = " ".join(c["text"] for m in result["output"] if m["type"] == "message"
                      for c in m["content"] if c["type"] == "output_text").strip()
    if (ref["name"] != name or str(ref["version"]) != version or
            result["status"] != "completed" or not answer):
        raise RuntimeError("No complete answer from the requested agent version. Try Replay.")
    return {"text": answer, "model": result["model"],
            "version": version, "tokens": result["usage"]["total_tokens"]}


def agent():
    transcript = transcribe()["text"]
    sources = knowledge(transcript)
    return {"draft": draft("2", sources["docs"], transcript), "docs": sources["docs"],
            "question": transcript}


def compare():
    sources = knowledge()["docs"]
    with ThreadPoolExecutor(2) as pool:
        return list(pool.map(lambda v: draft(v, sources), ("1", "2")))


def evidence():
    def results(evaluation, run):
        rows = azure(f"{project()}/evals/{evaluation}/runs/{run}/output_items",
                     resource="ai.azure.com")["data"]
        for item in rows:
            if item["status"] != "completed" or not all(
                    r["status"] == "completed" and isinstance(r["passed"], bool)
                    for r in item["results"]):
                raise RuntimeError("A saved check did not produce a result. Open its report or choose Replay.")
        return rows

    checks = results(setting("text_eval"), setting("text_run"))
    audio = results(setting("audio_eval"), setting("audio_run"))
    markers = {}
    for item in checks:
        tests = {r["name"]: r["passed"] for r in item["results"]}
        markers[item["datasource_item"]["version"]] = [tests["source_A"], tests["source_B"]]
    if len(checks) != 2 or set(markers) != {"1", "2"} or len(audio) != 1:
        raise ValueError("Unexpected saved evaluation size")
    score, = audio[0]["results"]
    if score["name"] != "task_completion_audio":
        raise ValueError("Unexpected audio evaluator")
    return {"markers": markers, "callPassed": score["passed"], "judge": score["sample"]["model"]}


def training():
    url = f"{project()}/files/{setting('training_file')}"
    info = azure(url, resource="ai.azure.com")
    if info["status"] != "processed" or info["purpose"] != "fine-tune":
        raise RuntimeError("The demo training file is not ready. Check Foundry or choose Replay.")
    rows = azure(url + "/content", resource="ai.azure.com", jsonl=True)
    counts = Counter(row["messages"][-1]["content"] for row in rows)
    if set(counts) != {"card", "claim", "review"}:
        raise ValueError("Unexpected training categories")
    return {"counts": dict(counts), "status": info["status"], "name": info["filename"]}


def pilot():
    expected = {"card": "card", "claim": "claim", "paper": "review", "letter": "review"}
    with ThreadPoolExecutor(2) as pool:
        return [{"case": key, "message": MESSAGES[key], "expected": expected[key], **result}
                for key, result in zip(expected, pool.map(decision, expected))]


EXERCISES = {"/quota": quota, "/clarify": clarify, "/router": router, "/audio": transcribe,
             "/knowledge": knowledge, "/agent": agent, "/no-policy": lambda: draft("2", []),
             "/improve": compare, "/evidence": evidence, "/tuning": training, "/pilot": pilot}


LIVE = """<script>
window.runFoundry = async path => {
  let reply;
  try {
    reply = await fetch('/'+path, {method:'POST',headers:{'X-Demo':'present'}});
  } catch {
    throw Error('Local presenter unavailable. Reopen Start Demo or use PowerPoint.');
  }
  const data = await reply.json();
  if (!reply.ok) throw Error(data.error);
  return data;
};
</script>"""

NAV = """<style>
#presenter{position:absolute;right:58px;top:28px;display:flex;gap:9px;align-items:center;z-index:5}
#presenter a,#presenter select{font:600 15px "Segoe UI",sans-serif;color:var(--muted);padding:7px 11px;
  border:1px solid var(--line);border-radius:10px;background:var(--panel);text-decoration:none;cursor:pointer}
#presenter a:hover,#presenter select:hover{border-color:var(--cyan);color:var(--cyan)}
#presenter .on{color:var(--cyan)}
</style><script>
const pageNo = Number(location.pathname.slice(1));
const total = SLIDE_COUNT;
const replay = typeof window.runFoundry !== 'function';
const pageLink = n => '/'+n+location.search;
const nav = document.createElement('nav');
nav.id = 'presenter';
const mode = LIVE_CONFIGURED
  ? `<a class="on" href="/${pageNo}${replay?'':'?replay'}">${replay?'Switch to live':'Replay'}</a>`
  : '<span class="on" title="Configure demo.local.json for live mode">Replay only</span>';
nav.innerHTML = `${mode}
  ${pageNo>1?`<a aria-label="Previous" href="${pageLink(pageNo-1)}">&larr;</a>`:''}
  <select title="Jump to slide" aria-label="Jump to slide"></select>
  ${pageNo<total?`<a aria-label="Next" href="${pageLink(pageNo+1)}">&rarr;</a>`:''}`;
const jump = nav.querySelector('select');
for (let n=1;n<=total;n++) jump.add(new Option(`${n} / ${total}`,n,false,n===pageNo));
jump.onchange = ()=>location.href=pageLink(jump.value);
document.querySelector('.slide-frame').append(nav);
addEventListener('keydown', e=>{
  if (e.target.matches('input,select')||e.altKey||e.ctrlKey||e.metaKey) return;
  if (e.key==='ArrowRight' && pageNo<total) location.href=pageLink(pageNo+1);
  if (e.key==='ArrowLeft' && pageNo>1) location.href=pageLink(pageNo-1);
  if (e.key==='Home') location.href=pageLink(1);
  if (e.key==='End') location.href=pageLink(total);
});
</script>"""


def read_blocks(path):
    slides = {}
    with ZipFile(path) as package:
        for name in package.namelist():
            if not name.startswith("ppt/webextensions/webextension") or not name.endswith(".xml"):
                continue
            block = parseString(package.read(name))
            prop = next((p for p in block.getElementsByTagNameNS("*", "property")
                         if p.getAttribute("name") == "contentBlockHtml"), None)
            if prop is None:
                continue  # PowerPoint also saves unrelated task-pane add-ins here.
            html = json.loads(prop.getAttribute("value"))
            for i, section in enumerate(SECTIONS, 1):
                if f'id="{section}"' in html:
                    nav = NAV.replace("SLIDE_COUNT", str(len(SECTIONS)))
                    nav = nav.replace("LIVE_CONFIGURED", json.dumps(SETTINGS is not None))
                    slides[f"/{i}"] = html.replace("</body>", nav + "</body>")
    if len(slides) != len(SECTIONS) or not all(MESSAGES[k] in slides["/3"] for k in ("paper", "card", "letter")):
        raise ValueError("Keep the expanded Ignite-2026-Foundry.pptx beside the launcher.")
    return slides


def read_slides():
    try:
        return read_blocks(DECK)
    except PermissionError:
        if os.name != "nt":
            raise
        # PowerPoint can hold an exclusive file lock even on an already saved deck.
        with tempfile.TemporaryDirectory() as temp:
            snapshot = Path(temp) / "snapshot.pptx"
            script = """
$ErrorActionPreference='Stop'
$p=[Runtime.InteropServices.Marshal]::GetActiveObject('PowerPoint.Application').Presentations.Item('Ignite-2026-Foundry.pptx')
if (([uri]::UnescapeDataString($p.Path) -split '[/\\\\]')[-1] -ne (Get-Location).Path.Split('\\')[-1]) {throw 'Wrong presentation'}
$p.SaveCopyAs((Join-Path $env:DEMO_TEMP 'snapshot.pptx'),24)
"""
            result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                                    env={**os.environ, "DEMO_TEMP": temp}, cwd=DECK.parent,
                                    capture_output=True, timeout=30)
            if result.returncode or not snapshot.exists():
                raise RuntimeError("Close the Foundry deck in PowerPoint and reopen Start Demo.")
            return read_blocks(snapshot)


class Presenter(BaseHTTPRequestHandler):
    def reply(self, code, content, mime="application/json"):
        payload = (content if mime == "text/html" else json.dumps(content)).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; img-src data:; "
                         "script-src 'unsafe-inline'; style-src 'unsafe-inline'; media-src data:; "
                         "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path, _, mode = self.path.partition("?")
        if self.headers.get("Host") != address or path not in slides or mode not in ("", "replay"):
            self.reply(404, {"error": "Not found"})
            return
        html = slides[path]
        if not mode and SETTINGS is not None:
            html = html.replace("</head>", LIVE + "</head>")
        self.reply(200, html, "text/html")

    def do_POST(self):
        if SETTINGS is None:
            self.reply(403, {"error": "Replay only. Configure demo.local.json and restart for live mode."})
            return
        if (self.headers.get("Host") != address or self.headers.get("Origin") != f"http://{address}"
                or self.headers.get("X-Demo") != "present" or self.headers.get("Content-Length", "0") != "0"):
            self.reply(403, {"error": "Use the local presenter."})
            return
        try:
            if self.path in EXERCISES:
                data = EXERCISES[self.path]()
            elif self.path.startswith("/route/") and self.path[7:] in MESSAGES:
                data = decision(self.path[7:])
            else:
                self.reply(404, {"error": "Unknown example."})
                return
        except RuntimeError as exc:
            self.reply(502, {"error": str(exc)})
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            self.reply(502, {"error": "No valid Azure response. Retry or choose Replay."})
        else:
            self.reply(200, data)


if __name__ == "__main__":
    slides = read_slides()
    with ThreadingHTTPServer(("127.0.0.1", 0), Presenter) as server:
        address = f"127.0.0.1:{server.server_port}"
        start = f"http://{address}/1" + ("?replay" if SETTINGS is None else "")
        print(f"Presentation: {start}   |   Leave this window open. Ctrl+C to stop.", flush=True)
        webbrowser.open(start)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Presentation stopped.")
