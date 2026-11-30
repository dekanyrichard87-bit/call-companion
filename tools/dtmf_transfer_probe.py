"""DTMF transfer probe v3 (preparation for 1.2.0): can Call Companion transfer a call with the PBX's in-call code?

Opennetworks set up in-call DTMF transfer (2026-11-24): #11 -> 101, #12 -> 102 ... Typed on Bria's in-call keypad
it works (verified 2026-11-24: Bria's Log.txt shows `url=tone:#;duration=200;oob`, `tone:1`, `tone:1`, then the PBX
sends BYE 0.44 s after the last digit). This probe sends the same code through the Bria Desktop API (GET /dtmf),
which answered 200 in the capabilities probe but was never verified to reach the PBX.

Diagnostic tool: not bundled in the exe / installer.
Run DURING an answered test call (e.g. your own mobile calling the company number, answered on your extension):
    cd d:\\callcompanion\\call-companion
    .venv\\Scripts\\python tools\\dtmf_transfer_probe.py
    (optional: --code "#11" --gap 0.25)

1. Lists the calls Bria reports; it needs exactly one call, answered and not on hold.
2. Asks for the code (default #11) and a confirmation: the call really IS transferred (that is the test).
3. Sends the code one tone at a time (GET /dtmf, <tone>X</tone>, `gap` seconds apart). UNVERIFIED: the spelling of
   '#' and '*' - if Bria answers 400 to '#', the variants 'pound' / 'hash' ('*': 'star') are tried and logged.
4. Watches for 8 s: does the call disappear from Bria (status call), and which `url=tone:` / BYE lines appear in
   Bria's Log.txt meanwhile (the same lines as with the keypad = the PBX got the code).
v2 (2026-11-24): v1 got 200 for every tone, but Bria logged no `url=tone:` line and nothing happened (twice), while
Bria reported the participant state 'ringing' although the call was answered (?). So v2 first FINDS a body form
that really plays a tone: it sends the harmless single digit '1' (the transfer codes start with '#') in several
spellings, one after the other, and after each one looks for `MediaResourceParticipant playing ... url=tone:1` in
Bria's Log.txt. Only with a form that produced that line is the transfer code sent. The raw status XML is logged
(digits masked) so the real participant state names become known.
v3 (2026-11-30): the Developer Guide's GET /dtmf takes `digit` + `tone` (pulse | start / stop); v1/v2 put the digit
into <tone>, so Bria parsed the request (200) but had no digit to play. v3 tries the documented parameters first.
Everything is printed and saved to %LOCALAPPDATA%\\CallCompanion\\dtmf_transfer_probe.txt (send that file).
"""
import argparse
import glob
import os
import re
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # repo root: bria_api.py
try:
    from bria_api import BriaApi, BriaApiError, parse_calls, xml_escape
except ImportError:
    sys.exit("A tools mappát a repóban hagyd (d:\\callcompanion\\call-companion\\tools), onnan futtasd.")

LINES = []
LOG_GLOB = os.path.expandvars(r"%APPDATA%\CounterPath Corporation\Bria Enterprise\*\*\Logs\Log.txt")
VARIANTS = {}           # v3: the guide lists # and * as digit values; no spelling variants needed
# (name, [body templates sent one after the other]): {cid} = Bria call id, {t} = digit.
# v3: the CounterPath Developer Guide documents GET /dtmf with the parameters `digit` (0-9, *, #) and `tone`
# ("pulse" = play the tone for a short time in the Bria 3 guide; "start" / "stop" in the Bria 4 guide). v1/v2 sent
# the digit AS the tone (<tone>1</tone>) - the wrong field; that is why nothing played. The exact XML layout is not
# in the guide excerpts found (attribute vs. element) -> UNVERIFIED, tried in this order:
DOC = '<tone digit="{t}">{v}</tone>'
FORMS = [
    ("tone@digit=pulse", ["<dtmf>\r\n " + DOC.replace("{v}", "pulse") + "\r\n</dtmf>"]),
    ("tone@digit start+stop", ["<dtmf>\r\n " + DOC.replace("{v}", "start") + "\r\n</dtmf>",
                               "<dtmf>\r\n " + DOC.replace("{v}", "stop") + "\r\n</dtmf>"]),
    ("callId+tone@digit=pulse", ["<dtmf>\r\n <callId>{cid}</callId>\r\n " + DOC.replace("{v}", "pulse")
                                 + "\r\n</dtmf>"]),
    ("callId+tone@digit start+stop",
     ["<dtmf>\r\n <callId>{cid}</callId>\r\n " + DOC.replace("{v}", "start") + "\r\n</dtmf>",
      "<dtmf>\r\n <callId>{cid}</callId>\r\n " + DOC.replace("{v}", "stop") + "\r\n</dtmf>"]),
    ("digit+tone=pulse", ["<dtmf>\r\n <digit>{t}</digit>\r\n <tone>pulse</tone>\r\n</dtmf>"]),
    ("digit+tone start+stop", ["<dtmf>\r\n <digit>{t}</digit>\r\n <tone>start</tone>\r\n</dtmf>",
                               "<dtmf>\r\n <digit>{t}</digit>\r\n <tone>stop</tone>\r\n</dtmf>"]),
    ("callId+digit+tone=pulse",
     ["<dtmf>\r\n <callId>{cid}</callId>\r\n <digit>{t}</digit>\r\n <tone>pulse</tone>\r\n</dtmf>"]),
]
PULSE_GAP = 0.15        # start -> stop: about the keypad's 200 ms tone


def send_form(req, templates, cid, t):
    """Send one digit with a form (one or two requests); returns the last (code, body) and all codes."""
    codes, last = [], (None, "")
    for i, tpl in enumerate(templates):
        if i:
            time.sleep(PULSE_GAP)
        last = req("dtmf", tpl.format(cid=cid, t=t))
        codes.append(last[0])
    return last, codes
RE_TONE = re.compile(r"MediaResourceParticipant playing.*?url=tone:([^;\s]+);")   # one line per tone
RE_BYE = re.compile(r"^(?:BYE|CANCEL) sip:")


def out(s=""):
    line = f"{datetime.now():%H:%M:%S.%f}"[:-3] + f"  {s}"
    print(line, flush=True)
    LINES.append(line)


def mask(s):
    return re.sub(r"\d(?=\d{3})", "#", re.sub(r"\s+", " ", s or ""))


def bria_log():
    files = [f for f in glob.glob(LOG_GLOB) if os.path.isfile(f)]
    return max(files, key=os.path.getmtime) if files else None


def read_from(path, pos):
    try:
        with open(path, "rb") as f:
            f.seek(pos)
            return f.read().decode("utf-8", "replace")
    except OSError as e:
        return f"(nem olvasható: {e})"


def save():
    folder = os.path.join(os.environ.get("LOCALAPPDATA") or ".", "CallCompanion")
    try:
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "dtmf_transfer_probe.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(LINES) + "\n")
        print(f"\nMentve: {path}  (ezt küldd el)")
    except OSError as e:
        print(f"\nNem sikerült menteni: {e}")


def tones_since(path, pos):
    """Tones Bria played since byte `pos` of its log (one `MediaResourceParticipant playing` line per tone),
    plus the BYE / CANCEL lines and the new end position."""
    text = read_from(path, pos) if path else ""
    tones, byes = [], []
    for ln in text.splitlines():
        m = RE_TONE.search(ln)
        if m:
            tones.append(m.group(1))
        elif RE_BYE.match(ln.strip()):
            byes.append(ln.strip()[:60])
    return tones, byes, (os.path.getsize(path) if path else 0)


def main():
    ap = argparse.ArgumentParser(description="DTMF transfer probe")
    ap.add_argument("--code", default="", help='átkapcsolási kód, pl. "#11" (alap: rákérdez)')
    ap.add_argument("--gap", type=float, default=0.25, help="szünet a jelek között, mp (alap 0.25)")
    args = ap.parse_args()

    out("DTMF transfer probe v3")
    api = BriaApi({"timeout_s": 5}, "CallCompanion/dtmf-probe")
    try:
        ws = api._open()
    except BriaApiError as e:
        out(f"Nem sikerült kapcsolódni a Briához: {e.code} {e.detail}")
        return

    def req(kind, body):
        nonlocal ws
        try:
            return api._request(ws, kind, body)
        except BriaApiError as e:
            try:
                ws.close()
            except Exception:
                pass
            ws = api._open()
            return f"ERR {e.code}", e.detail

    def calls(raw=False):
        code, body = req("status", "<status>\r\n <type>call</type>\r\n</status>")
        if code != 200:
            out(f"status call -> {code} {mask(body)[:160]}")
            return None
        if raw:
            out(f"status call nyers XML: {mask(body)[:600]}")
        return parse_calls(body) if body.strip() else []

    try:
        if input("\nFelvetted már a hívást, és megy a hang? [i/N]: ").strip().lower() not in ("i", "igen", "y"):
            out("Előbb vedd fel a hívást (a csörgő hívásnál a jel nem megy át), aztán indítsd újra.")
            return
        cl = calls(raw=True)
        if cl is None:
            return
        out(f"Hívások a Briában: {len(cl)}")
        for c in cl:
            out(f"  id={c.call_id} hold={c.hold or '-'} számok={[mask(n) for n in c.numbers]} "
                f"állapot={c.states}")
        if len(cl) != 1:
            out("Pontosan egy hívás kell (felvéve, nem tartva). Kilépek.")
            return
        call = cl[0]
        if call.held_locally:
            out("A hívás tartva van - tartásnál nem megy át a jel. Folytasd a hívást, és indítsd újra.")
            return
        cid = xml_escape(call.call_id)

        log_path = bria_log()
        out(f"Bria napló: {log_path or 'NEM TALÁLHATÓ - a formák nem ellenőrizhetők, kilépek'}")
        if not log_path:
            return

        # --- 1. which body form really plays a tone? (digit '1' alone is harmless: the codes start with '#')
        out("=== 1. lépés: melyik formára szól a jel? ('1' próbajel, ártalmatlan) ===")
        pos = os.path.getsize(log_path)
        form = None
        for name, tpls in FORMS:
            (rc, rb), codes = send_form(req, tpls, cid, "1")
            rc = "/".join(str(c) for c in codes)
            time.sleep(0.8)
            tones, byes, pos = tones_since(log_path, pos)
            out(f"{rc}  forma {name:<18} -> naplóban: {''.join(tones) or '-'}  {mask(rb)[:80]}")
            if byes:
                out(f"  a hívás közben véget ért ({byes[0]}) - kilépek")
                return
            if tones:
                form = (name, tpls)
                break
        if not form:
            out("EREDMÉNY: a dokumentált formák egyikére sem játszott le jelet a Bria "
                "-> hibajegy a gyártónak (GET /dtmf).")
            return
        out(f"Működő forma: {form[0]}")

        # --- 2. the transfer code with that form
        code = args.code.strip() or input("\nÁtkapcsolási kód (Enter = #11): ").strip() or "#11"
        if not re.fullmatch(r"[0-9*#]{1,12}", code):
            out(f"Érvénytelen kód: {code!r} (csak 0-9, * és #).")
            return
        if input(f"A(z) {code} elküldése ÁTKAPCSOLJA a hívást. Mehet? [i/N]: ").strip().lower() not in (
                "i", "igen", "y"):
            out("Megszakítva (a próbajel eredménye fent van).")
            return
        out(f"=== 2. lépés: kód {code}, szünet {args.gap:g} s ===")
        pos = os.path.getsize(log_path)
        t0 = time.monotonic()
        for idx, ch in enumerate(code):
            ok = False
            for tone in VARIANTS.get(ch, [ch]):
                (rc, rb), codes = send_form(req, form[1], cid, xml_escape(tone))
                rc = "/".join(str(c) for c in codes)
                got = []
                for _ in range(5):                         # Bria writes the line within a few hundred ms
                    time.sleep(0.1)
                    got, _, _ = tones_since(log_path, pos)
                    if len(got) > idx:
                        break
                out(f"{rc}  dtmf {tone!r}  naplóban eddig: {''.join(got) or '-'}")
                if len(got) > idx:
                    ok = True
                    break
            if not ok:
                out(f"A(z) {ch!r} jel nem szólt meg - a próba itt megáll.")
                break
            time.sleep(args.gap)
        t_sent = time.monotonic()

        out("Figyelek 8 mp-ig: eltűnik-e a hívás a Briából...")
        gone_at = None
        while time.monotonic() - t_sent < 8:
            cl = calls()
            if cl is not None and not any(c.call_id == call.call_id for c in cl):
                gone_at = time.monotonic() - t_sent
                break
            time.sleep(0.3)
        time.sleep(0.5)
        tones, byes, _ = tones_since(log_path, pos)
        out(f"A hívás {'véget ért %.2f s-mal az utolsó jel után' % gone_at if gone_at is not None else 'NEM ért véget 8 mp alatt'}"
            f" (küldés összesen {t_sent - t0:.2f} s)")
        out(f"Bria naplójában látott jelek: {''.join(tones) or '-'}, BYE/CANCEL: {len(byes)}")
        if "".join(tones) == code and gone_at is not None:
            out(f"EREDMÉNY: az API-s átkapcsolás MŰKÖDIK (forma: {form[0]}).")
        elif "".join(tones) == code:
            out("EREDMÉNY: a jelek elmentek, de a hívás nem ért véget -> kérdés a központnak (időzítés?).")
        else:
            out("EREDMÉNY: a naplóban nem ugyanazok a jelek jelentek meg, mint a kód.")
        out("Kérlek, írd meg azt is: csörgött-e a célmelléken, és mit hallott a hívó.")
    finally:
        try:
            ws.close()
        except Exception:
            pass
        save()


if __name__ == "__main__":
    main()
