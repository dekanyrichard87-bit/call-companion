# Call Companion

**Version 1.0.0** · Windows 10/11 x64 · one-click installer with automatic updates (built with Python 3.11+ / PySide6)

Call Companion is a small tray application that watches the **Bria Enterprise** softphone and, the moment a
call rings, shows a frameless pop-up card (dark or light, see [Themes](#themes)) in the bottom-right corner of the screen (it steps left of Bria's own
call notification, Bria's window and other pop-ups, and slides back when they are gone). The card shows the
caller's number immediately and, a moment later, the caller's **name from MiniCRM** and, a little later still, the
caller's **company**, with one-click buttons to open the contact in MiniCRM, search the number on Google, or copy it.
While you talk, the card stays open and counts the call duration; a **missed call** stays on screen until you close
it; and **outgoing calls** get the same card and lookup for the number you dial. The card can **answer** or **decline**
a ringing call, put the caller **on hold**, **hang up**, and, where Bria allows it, **transfer** the call to a
colleague's extension with one click (Bria Desktop API). One click on
the tray icon opens the **main window**: a plain "everything OK" line and the **persistent call history** (name and
company, outcome, talk time; kept across restarts). Technical tools live in a separate **developer mode**.

It needs **no API keys and no separate MiniCRM login**: it reuses the MiniCRM session of the Chrome profile you
are already logged in with, delivered by a tiny Chrome extension.

On a user's PC it is a single **`CallCompanion-Setup-<version>.exe`**: no Python, no admin rights, autostart at logon,
an entry in *Settings > Apps* for uninstalling, and **automatic updates** from this repository's GitHub Releases.

- [How it works](#how-it-works)
- [What works in this release](#what-works-in-this-release)
- [Known limits and workarounds](#known-limits-and-workarounds)
- [Installing on a PC (setup .exe)](#installing-on-a-pc-setup-exe)
- [Building the installer and publishing updates](#building-the-installer-and-publishing-updates)
- [Setup and first run](#setup-and-first-run)
- [Configuration reference](#configuration-reference)
- [Logs and troubleshooting](#logs-and-troubleshooting)
- [Security and privacy](#security-and-privacy)
- [Roadmap](#roadmap)
- [Project layout](#project-layout)
- [Versioning and releases](#versioning-and-releases)

---

## How it works

```
 Chrome (logged in to MiniCRM)                              Bria Enterprise
   extension/background.js                                    writes ...\Bria Enterprise\6.0\<profile>\Logs\Log.txt
   extension/content.js (wake-up poke)                                  |
   cookies of *.minicrm.hu                                              |  tailed every 0.1 s
        |  POST 127.0.0.1:48653/ext/session                              |
        v                                                                v
   local_api.LocalApi                                       detectors.BriaLogDetector
        |  session cookies                                      |  CallEvent: ringing / answered / ended
        v                                                       v
   crm.MiniCrmClient  <---- lookup(number) ----  main.Controller (Qt main thread)
        |                                                       |            |
        |  POST https://r3.minicrm.hu/60171/Batch               |            |  health, call log
        v                                                       v            v
   MiniCRM  --> name + profile link  ---------------->  overlay.CallOverlay   status_window.StatusWindow
                                                        (pop-up card)         (fed by StatusModel)
```

**Life of an incoming call**

1. Bria logs the SIP `INVITE`. `BriaLogDetector` reads the caller from the `From:` header, normalises it
   (`00036301234567` -> `+36301234567`) and emits a `ringing` event.
2. The controller shows the card **at once** with the number and "Looking up...", with **✓ Felvesz** and
   **✕ Elutasít** (a call you dial gets **✕ Bontás**).
3. A background thread asks MiniCRM for that number (see [lookup](#minicrm-lookup)), normally in about 360 ms. The card
   updates with the **name** and enables the MiniCRM button. Repeat callers are answered from an in-memory cache.
4. **Stage 2, in the background:** if the name is known but no company came with it, a second request fetches the
   contact's detail record (about 120 ms) and the **company** appears on the card's second line. The name never waits
   for it. If the request fails or finds no company, nothing changes on the card.
5. When you answer, the card stays open as a **HÍVÁSBAN** card with animated sound-wave bars and a live duration
   counter (`00:15`, `01:42`, then `1:02:03`) and keeps the name, company, number and buttons. It adds
   **⏸ Tartás** (hold / **▶ Folytatás**), **✕ Bontás** and, only if this Bria offers transfer, **↪ Átkapcsolás**, which
   opens the saved colleagues on the card: one click on a name transfers the call (see
   [Bria call control](#2b-bria-call-control-hold-and-transfer)).
6. When the call ends (`BYE`) the card stays for 3 s with **HÍVÁS BEFEJEZVE** and the final talk time (or
   **ÁTKAPCSOLVA**, **ELUTASÍTVA**, **MÁSHOL FOGADTÁK**, **NEM VETTÉK FEL**), then fades out. The mouse over the card
   pauses this.
7. If the caller gives up before you answer (`CANCEL`), the card turns into a burgundy **NEM FOGADOTT HÍVÁS** card that
   stays until you close it (see below). Calls you decline, calls answered on another phone (`Reason: ... completed
   elsewhere`) and calls that fail do not count as missed.
8. An **outgoing call** (you dial in Bria) shows the same card with **KIMENŐ HÍVÁS**, looks up the *dialled* number the
   same way, switches to the duration counter when the other side answers. An unanswered outgoing call never becomes a
   missed-call card.

**The card, top to bottom**

```
 ((•)) BEJÖVŐ HÍVÁS                               ✕     (KIMENŐ HÍVÁS / HÍVÁSBAN 01:42 / TARTVA / NEM FOGADOTT HÍVÁS ×2 · 08:41)
 Neupert Márk                  line 1  name: large, bold
 Minta Kft.                    line 2  company: medium (hidden when MiniCRM has none)
 +36 30 525 6058               line 3  phone number: small, muted
 [ Felvesz ] [ Elutasít ]                         only while ringing (a call you dial: [ Bontás ])
 [ Tartás ] [ Átkapcsolás ] [ Bontás ]             only during a call; Átkapcsolás only if this Bria offers transfer
   [ Kovács Péter · 102 ] [ Nagy Éva · 103 ]   after Átkapcsolás: one click transfers
 [          Visszahívás          ]               only on a missed-call card (green, 0.10.0-beta.2)
 [ M MiniCRM ] [ G Google ] [ Másolás ]
```

Every button has a drawn icon (phone, hang-up, pause / play, transfer, "M" for MiniCRM, "G" for Google, copy,
✓ when copied; `icons.py`, the shapes of the design canvas, crisp at any DPI and in both themes).

```
```

**Visual states.** Ringing / dialling: a soft glow pulses around the card (green incoming, mauve outgoing) and the
header icon shows ripples with a short handset "wiggle"; the text and buttons never move. In a call: animated
sound-wave bars and a blue accent. On hold: a breathing amber pause sign. Missed: a deep burgundy tint and accent bar.
The animations run only while a card rings or a call is live.

**Missed-call cards.** A missed call stays on screen **indefinitely** until you close it with **✕**, or open the contact
(**MiniCRM**) or search the number (**Google**), which counts as dealt with. **Copy** keeps the card. Several cards can
be on screen: the live call (or a notice) is at the bottom, the missed-call cards are stacked above it, the newest
nearest to the bottom. A repeated missed call from the same number replaces the older card and counts up (`×2`, `×3`).
At most 4 missed-call cards are kept (the oldest is closed to make room). The name and company of a missed call are
filled in even if the lookup finishes after the caller hung up.

Before the lookup answers, the number is the big line and "Keresés a MiniCRM-ben…" sits below it. An unknown caller
shows **Ismeretlen hívó** with the number below; a failed lookup shows the number, "Sikertelen keresés" and the reason
(it is not shown as unknown, because the caller is not known to be unknown).

Every call is also saved to the **call history** (`history.db`): time, direction, number, name, company, outcome, talk
time and a transfer note. The main window shows it **grouped by day** under headers like *Ma · 12 hívás · 3 nem
fogadott*, *Tegnap*, *Hétfő, november 10.*, *2026. október 28., kedd* (one click folds / unfolds a day; *Ma* and
*Tegnap* are open, older days folded; a search or filter opens every day with hits). Two filter rows: *Összes / Nem
fogadott* and *Bármikor / Mai / Tegnap / A héten / Múlt héten* (weeks Monday-Sunday); the date filter and the search
look at the whole stored history, not only the newest 300 calls. Every row (0.10.0-beta.2) has the time and four
32x32 buttons at its right end, vertically centred: **Visszahívás** (Bria dials the number; only for numbers with at
least 6 digits and with Bria control on; disabled while a call rings or runs), **MiniCRM** (only when the caller is in
MiniCRM, otherwise the slot stays empty), **Másolás** (turns into a green ✓) and **Google**. At rest they show at 72 %,
over the row they get a soft background, the button under the mouse a stronger one and a tooltip (*Visszahívás: +36 …*).
In a missed-call row the Visszahívás icon is always green. One click, no selection needed (keyboard: Enter =
MiniCRM, Ctrl+C = copy). **Right click** on a row whose number has no MiniCRM name (*Ismeretlen hívó*, *Keresés
sikertelen*) offers **Újrakeresés a MiniCRM-ben** (1.0.0-rc.2): the number is searched again and the row (and the
stored history) gets the name and company - for a contact added since the call. The row's direction arrow, the day headers' chevrons, the ⚙ and the search icon are drawn
too. The time and the actions keep their place however narrow the window is.

**Visszahívás** (call back) starts an outgoing call through the Bria Desktop API (`GET /call`); the number is sent in
the national form (`+36301234567` -> `06301234567`, other countries `00...`) with the MiniCRM name as display name.
The row shows a green ✓; on a missed-call card it confirms *VISSZAHÍVÁS INDÍTVA* and closes. The outgoing call then
gets its normal card from Bria's log. The same number is not dialled twice within 3 s.

### Call panel in the main window

While the **main window is the active window** (0.10.0-beta.3), a call - incoming or outgoing - opens at the top of
the main window, under the status line, instead of the pop-up card: same states and buttons as the card, with the
note *a kártya helyett, mert a főablak aktív*. If the window loses the focus, is minimised or closed during the call,
the card appears at once (and stays a card). A missed call stays in the panel until you handle it (Visszahívás,
MiniCRM, Google, ✕); leaving the window first turns it into a missed-call card. Opening ⚙ Beállítások also moves the
call to the card (the dialog takes the focus). Switch it off on ⚙ Beállítások > Megjelenés (*Ha a főablak aktív, ott
jelenjen meg a hívás (kártya helyett)*). Older history rows show their day under the time (*Tegnap*, *Tegnapelőtt*,
*nov. 10.*).

### Themes

**⚙ Beállítások > Megjelenés** (0.10.0): **Sötét**, **Világos** or **Rendszer szerint** (default). One click switches
at once, without a restart: the main window, the settings, the developer tools, the tray menu and an open call card
re-style themselves. *Rendszer szerint* follows Windows' app theme (*Settings > Personalisation > Colours > Choose your
app mode*); the app re-reads it when Windows reports a change and whenever one of its windows opens. The call card
keeps its state colours in both themes (light mode uses darker shades that read on white). All colours live in
`theme.py`; the choice is saved in `settings.json` (`"theme"`). Log lines: `theme: ...`.

**Two levels of interface.** Normal mode (default): the tray menu has only *Állapot*, *Híváselőzmények* and *Kilépés*;
the main window shows one plain state line ("Minden rendben • Aktív", or the problem in plain Hungarian with an error
code and **📋 Hibajelentés másolása**) and the history. The **⚙** gear (top right) opens **Beállítások**: *Mellékek*, *Megjelenés*,
*Fejlesztői mód*, *Névjegy* (version, author, update state, *Frissítések keresése*). **Developer mode** (switch in
Beállítások > Fejlesztői mód)
adds *Fejlesztői eszközök*: detailed health of every part, MiniCRM re-check, Bria control check, update check, call
simulator, live `app.log` view and "clear history"; the tray menu gets test calls, re-check and update check too.

| Error code | Shown as | What to do |
|---|---|---|
| `BRIA-LOG` | A Bria hívásai most nem láthatók | Is Bria running (Log Level Verbose)? Restart Call Companion |
| `MINICRM-LOGIN` | Jelentkezzen be a MiniCRM-be | Log in to MiniCRM in Chrome; calls still pop up, without names |
| `MINICRM-INACTIVE` | A MiniCRM munkamenet még nem aktív | Chrome is logged in but MiniCRM refuses the session; the app re-checks after 5/10/20/40 s, then every minute. Still red after a few minutes: log out of MiniCRM and in again (1.1.0-beta.3) |
| `EXT-OFFLINE` | Nincs kapcsolat a Chrome-mal | Open Chrome with MiniCRM; check that the extension is on |
| `EXT-OLD` | Frissítse a Chrome bővítményt | The app shipped a newer extension: `chrome://extensions` > Call Companion > ↻ (1.0.0) |
| `MINICRM-NET` | A MiniCRM most nem érhető el | Internet connection |
| `API-PORT` | A program egy része nem tudott elindulni | Port 48653 is taken: restart the PC |
| `BRIA-API` | A kártya hívásgombjai nem működnek | Allow the app in Bria's API prompt; Bria running? |

**Components**

| File | Role |
|---|---|
| `main.py` | Entry point, tray icon and menu, `Controller` (glues events, lookup, card and status together), autostart |
| `detectors.py` | `BriaLogDetector`: tails Bria's `Log.txt` and rebuilds call state (incoming and outgoing, with the end reason) from the SIP messages in it |
| `events.py` | `CallEvent` (kind, call id, number, source, `direction` in/out, end `reason`) and `normalize_number` |
| `local_api.py` | Local HTTP server on `127.0.0.1:48653` for the extension (`/ext/session`, `/ext/ping`) and test events (`/event`) |
| `crm.py` | `MiniCrmClient`: session cookies, MiniCRM lookup (name, then company), duplicate-profile handling, caching, connection warm-up, diagnostics |
| `overlay.py` | `CallOverlay`: the frameless dark card (name / company / number lines), animated states (ringing, outgoing, in call, on hold, missed, ended with linger), hold / transfer controls, card stacking, buttons, fade animations |
| `status_window.py` | `StatusModel` (data, plain-language summary, problem report) and `MainWindow` (normal mode: state line and call history) |
| `dev_window.py` | `DevWindow`: developer tools (health details, re-checks, simulator, live log) |
| `history.py` | `HistoryStore`: the persistent call history (SQLite `history.db`) |
| `settings.py` | `Settings`: values changed inside the app (developer mode, theme, extension list) in `settings.json` |
| `bria_api.py` | `BriaApi`: Bria Desktop API client (local secure WebSocket) for answer, decline / hang up, hold, resume and transfer (only offered when this Bria knows the command) |
| `settings_dialog.py` | **Beállítások** (⚙): Mellékek, Megjelenés (theme tiles), Fejlesztői mód, Névjegy |
| `icons.py` | Drawn icons (shapes of the design canvas, rendered with QtSvg; "M" / "G" marks), per theme |
| `call_panel.py` | `CallPanel`: the call inside the active main window (mirrors the hidden card, presses its buttons) |
| `theme.py` | Dark / light palettes, *Rendszer szerint* (Windows app theme), live switching, all style sheets, title bar colour |
| `extensions_dialog.py` | `ExtensionsEditor`: the colleagues' extensions used by **↪ Átkapcsolás** (read-only list, edit form, inline delete confirmation) |
| `extension/` | Chrome MV3 extension 1.0.0 (new icons; 0.9.0 behaviour): `background.js` relays the MiniCRM session cookies and checks every 30 s whether the app restarted, `content.js` pokes the worker so the sync is fast, `popup.html` / `popup.js` = the toolbar popup, `icons/` |
| `probe.py` | `--probe-bria`: captures what Bria writes during a test call (for adapting the parser) |
| `updater.py` | Auto-update: checks GitHub Releases, downloads and verifies the installer, runs it silently when no call is active |
| `config.py` / `config.json` | Defaults, the shipped config and optional per-user overrides (deep-merged) |
| `version.py` | Version number and update repository (single source of truth for the app, the exe and the installer) |
| `build.ps1`, `callcompanion.spec`, `installer.iss`, `assets/` | Build: PyInstaller exe, Inno Setup installer (autostart, uninstaller), app icon |

### MiniCRM lookup

MiniCRM's web interface is a single-page app, so there is no page to download and parse. The app sends the same
background request the MiniCRM search page sends:

```
POST https://r3.minicrm.hu/60171/Batch    (form data: Rpc/List, Page.Search.Index, Query=<number>, Type=Person, Page=0)
-> {"Rpc/List": {"Status": 200, "Body": {"Items": [{"Type": "Person", "Name": "...", "Url": "#AddressBook/<id>"}]}}}
```

`Type=Person` is what the search page sends when you pick the **Személy** filter: MiniCRM then returns person cards
only. Without it, a number that is tied to dozens of deals (`Adatlap`) fills the first result pages with deals, and
the person card can sit on page 6 (a real case: 130 results, the person on page 6).

The caller is resolved in three tiers, cheapest first:

1. **Person search** (the normal case, one request). Page 1 of the `Type=Person` search; the **first `Person` with a
   name** wins: its `Name` is shown and its `Url` becomes the MiniCRM button. The other `Person` items of the same
   result are kept as *alternates* (see [duplicate profiles](#duplicate-profiles-and-the-company)). The number is searched in this order,
   stopping at the first hit:

   | Hungarian number | Other numbers |
   |---|---|
   | 1. `06301234567` | 1. `+4915123456789` |
   | 2. `+36301234567` (sent as `%2B...`) | 2. `4915123456789` |
   | 3. last 9 digits (`301234567`) | 3. last 9 digits |

2. **Paging (safety net).** If MiniCRM returns non-Person items despite the filter, or `search_type` is empty, a
   warning is logged and the remaining result pages are fetched **in parallel** (at most `search_max_pages`) until a
   person turns up. The number of pages comes from a count field in the response when there is one; otherwise a full
   page is assumed to have followers. A failed page is reported as a lookup error, never as "unknown".
3. **Deal subtext (last resort).** If no person exists under any spelling, one unfiltered request looks at the deal
   cards. Their sub-line reads like `Kis István, 06305256058`; the name is the segment just before the one that
   holds the caller's number. It is used **only when all matching cards name the same person**: several different
   names (for example a switchboard number) count as ambiguous and the caller stays unknown, because a wrong name on
   the card is worse than none. The MiniCRM button then opens the deal, not a person. This costs one extra request
   for callers that MiniCRM does not know at all.

Numbers shorter than 6 digits (internal extensions, "Anonymous") are not looked up. Failures are shown on the card
("Lookup failed" plus the reason) instead of a misleading "Ismeretlen hívó" (unknown caller).

**Result cache** (in memory): a found name is kept for 12 hours, "not found" for 5 minutes (so a contact you just
added is picked up without restarting the app), and errors are never cached. The cache entry keeps the alternates too.
The times are constants in `crm.py` (`FOUND_TTL_S`, `NOT_FOUND_TTL_S`, `COMPANY_TTL_S`), not config keys.

### Company name (stage 2)

MiniCRM's search result holds only name, e-mail and phone, so the company comes from the contact's **detail record**,
the same background request MiniCRM's own contact page sends when you open `#AddressBook/<id>`:

```
POST https://r3.minicrm.hu/60171/Batch    (two requests in one: Rpc/Account/MainInfo/<id> and Rpc/Account/DetailedInfo/<id>)
-> {"Rpc/Account/MainInfo/<id>": {"Status": 200, "Body": {"BusinessRelated": {"Name": "Minta Kft."}, ...}}, ...}
```

- The company is read from `Body > BusinessRelated > Name`. Without a `company_path` the app searches the answer for
  the shallowest field called `BusinessRelated`, `CompanyName`, `Company`, `BusinessName`, `Business`, `Organization`,
  `Organisation` or `Employer` (an object's `Name`, or a list's first entry). **The first company wins** when there
  are several, and it is shown **exactly as stored in MiniCRM**.
- The name is shown first (about 360 ms) and the company follows when the detail request answers. It runs on a worker
  thread, so a slow or failing request never delays or breaks the name.
- It is **off until `company_request` is set** in `config.json` (the request is MiniCRM specific; see
  [Company name settings](#company-name-settings-stage-2)). If the search result itself already carries a company, no
  second request is made.
- A found company is cached per contact id for 12 hours; "no company" is re-checked after 5 minutes; failures are
  never cached.

#### Duplicate profiles and the company

One caller can exist as two `Person` profiles under the same number, for example a private profile (`@gmail.com`)
and a business profile (`@feszultseg.hu`). Only the business one carries the company. The app handles it like this:

1. The **name and the MiniCRM button come from the first hit**, exactly as before, so the card is as fast as ever.
2. In stage 2 the company is looked up on the shown profile first. If that profile has none, the **other `Person`
   items of the same search** are tried in search order, one detail request each, **at most 3 profiles per call**
   (`COMPANY_MAX_CANDIDATES` in `crm.py`). The first company found wins.
3. **Same-name guard** (`company_same_name`, default `true`): only alternates with the **same name** (case and spacing
   ignored, accents not) are tried. A different person who happens to share the number (a colleague, a relative) never
   lends their company to the card. Set it to `false` to accept any profile with that number.
4. If a request fails (network, expired session, HTTP error), the remaining candidates are not tried and nothing is
   cached, so the next call retries.

The MiniCRM button keeps pointing at the profile of the shown name, even when the company came from another profile.

---

## What works in this release

New in 1.1.0 (see the CHANGELOG; preview: `python main.py --demo-missed`, `python main.py --whatsnew`,
`python status_window.py`):

- **Withheld numbers**: Bria logs them as `000anonymous@<pbx>`; the card and the history say *Rejtett szám* (no
  MiniCRM search, no copy / Google / Visszahívás). Rows saved before 1.1.0 as `000` show the same.
- **Missed-call cards fold**: the newest `ui.missed_full` (2) stay full size, older ones fold to two lines and unfold
  with a click; at most `ui.missed_max` (6). A **caller who is reached later** (calls again and you answer, or you
  call back and they answer) loses the missed card by itself; the history row gets a green note.
- **Bria's toast no longer covers missed cards** while a call rings in the main window's call panel.
- **History**: a stronger day band with the full date (*Ma · november 19., csütörtök*) and **Mind összecsuk /
  Mind kinyit**.
- **Visszajelzés** (speech-bubble button next to ⚙, tray menu): bug or idea to the author by e-mail through
  Formspree, optionally with the end of `app.log` (phone numbers and names masked). Without a form id or network: the
  text goes to the clipboard and the e-mail program opens.
- **Újdonságok** after an update (once; tray menu any time), from `assets/whatsnew.md`.
- **Továbbment**: a call the PBX passes on to the next extension (it rang at least ⚙ Beállítások > Mellékek >
  Továbbadás seconds, measured from Bria's log timestamps) is *Továbbment*, not a missed call; every CANCEL is logged
  (`cancel: ...`).
- **Licence preparation** (`licensing.py`, `tools/make_license.py`): signed offline licence files; nothing is
  restricted, the Névjegy page says *Belső használat*.

New on the road to 1.0 (0.6.0 - 0.9.0-rc.1, see the CHANGELOG):

- **Persistent call history** with name and highlighted company, outcome, talk time, transfer note; filters and search.
- **Normal mode vs developer mode**: plain main window and short tray menu for everyone; technical tools behind a switch.
- **Plain-language problems** with an error code and a one-click problem report.
- **No double-clicks**: one click on the tray icon, one click to select a call, dedicated buttons for every action.
- **Animated card states** (ringing glow + icon wiggle, in-call sound waves, hold, burgundy missed card) and a 3 s
  **linger** with the outcome before the card fades; green confirmation on copy and other quick actions.
- **Hold / resume** from the card (verified live on Bria Enterprise 6.8.8.1) and **one-click transfer** to saved
  extensions (Bria Desktop API), shown only when Bria offers transfer (0.9.0-rc.1; works on Bria 6.8.8.2 since
  1.2.0-beta.1, which sends the target as `<targetNumber>`).
- **Answer / decline / hang up** from the card (0.9.0-rc.1, verified live: Bria logs a declined call as `rejected`).

Carried over from earlier releases:

- **Caller resolution from MiniCRM** through the `Batch` search request with the Person-only filter (callers with
  dozens of deal cards still resolve on page 1), the three-step number fallback, the paging and deal-subtext
  fallbacks described above, and an in-memory cache with expiry.
- **Pop-up card** with live updates: ringing or dialling, in call (live duration), ended (fades out), missed (stays),
  and a notice card when the MiniCRM login has expired. Buttons: MiniCRM profile, Google search, copy number, close.
  The card sits above the taskbar, never steals keyboard focus, and survives back-to-back calls. Line order: **name**
  (large, bold), **company** (medium, hidden when there is none), **phone number** (small, muted).
- **Call duration counter**: an answered call keeps its card open with a live `mm:ss` counter until the call ends.
- **Persistent missed-call cards**: a missed call stays until you close it; stacked, counted per number, name and
  company filled in even if they arrive late (config: `ui.missed_persistent`, `ui.missed_max`, `ui.missed_close_on_action`).
- **Corner first, step aside when occupied** (0.9.0-rc.2, replaces the fixed 380 px offset of 0.5.1): the cards live
  in the bottom-right corner of the primary screen's work area. While an incoming call rings, the area of Bria's
  toast is kept free by rule (the toast is a native Windows notification that no program can see); Bria's main window
  and small always-on-top pop-ups of other programs (e.g. Viber) are found with one window scan. The whole stack moves
  left of them, bottoms aligned, 12 px gap, and slides back (~150 ms) when they go away; never while the mouse is over
  a card. A Bria window that other windows cover completely does not count (1.0.0-rc.3). `ui.placement: "fixed"` restores the old corner + offset behaviour.
- **Outgoing calls**: the card and the MiniCRM lookup (name and company) also work for the number you dial from Bria.
- **Faster start-up sync**: the Chrome extension retries every 2 s for 2 minutes after the app was not reachable, and a
  MiniCRM tab pokes it every 5 s, so the session usually arrives within seconds of the app starting.
- **Company name in two stages**: the name appears first, the company follows from the contact's detail record
  (`BusinessRelated`), also for callers with a private and a business profile under one number (same-name guard).
  Optional and off until `company_request` is configured.
- **Main window** (since 0.6.0 replaces the status window): one click on the tray icon, the tray menu entries
  *Állapot* / *Híváselőzmények* or `python main.py --show`; the X button hides it to the tray. It opens in the
  bottom-right corner of the usable screen area, just above the taskbar and clock. The interface text is Hungarian.
- **Re-check feedback** (developer tools): the re-check button greys out while the check runs and a result line says what happened. Without
  an active Chrome extension it tells you to open Chrome with MiniCRM logged in; with no answer after 8 s it reports a
  timeout and re-enables the button.
- **Direct profile opening**: the MiniCRM button opens the contact (`.../60171/#AddressBook/<id>`) in the default browser.
- **Session sync without any login**: the Chrome extension pushes the MiniCRM cookies at browser start, on every
  cookie change and as a heartbeat every 5 minutes; since 0.9.0 it also asks the app every 30 s (`/ext/ping`) whether
  it still holds the session, so after an update or restart the names are back within 30 s (before: up to 5 minutes).
  If the app is not reachable it retries every 15-30 s until it is. **Toolbar icon** (0.9.0): a red `!` while the app
  is not reachable; one click opens a popup with the state (*Kapcsolódva ✓ / A Call Companion nem fut*, MiniCRM
  login, last sync) and a **Szinkron most** button. The app shows `EXT-OLD` when the extension is older than the one
  it shipped with.
  The app warns when the session is missing or expired, and the developer tools flag the extension after 12 minutes
  without a push.
- **Connection warm-up**: a light request about every 30 s keeps one connection to MiniCRM open so the lookup at ring
  time does not pay for a new TLS handshake.
- **Bria Enterprise detection** from `Logs\Log.txt` (ring, answer, hang-up, missed call, rejected call; outgoing
  calls are ignored; mid-call re-INVITEs do not close the card).
- **Windows integration**: tray icon, single-instance lock, per-user autostart through a Startup-folder shortcut (no admin rights).
- **Installer and updates (0.5.0)**: one setup `.exe` (per-user, no UAC), Start menu entries, uninstaller in
  *Settings > Apps*, and automatic updates from GitHub Releases (SHA-256 verified, never during a call).
- **Diagnostics**: one log line per MiniCRM request (status, URL, page, item type counts, timing), optional raw response dumps,
  and `--probe-bria` to capture Bria's log format.

---

## Known limits and workarounds

| Limit | Why | Workaround / plan |
|---|---|---|
| **First call right after boot can still fail** with "no MiniCRM session yet" | The app starts before Chrome and the extension have delivered the cookies. Since 0.4.0 the extension retries every 2 s for 2 minutes (and a MiniCRM tab pokes it every 5 s), so this should take seconds, but it has not been timed on the office PC | Make sure Chrome (with MiniCRM logged in) is running before the first call; the main window shows *Minden rendben • Aktív* once the session has arrived. Optional later: keep the last session encrypted per user |
| **Lookup time not re-measured with warm-up** | 0.2.0 measured about 1.2 s for the first lookup after a session sync (connection setup plus MiniCRM's search time). Warm-up should remove the connection part; the lookup log line now shows `warm=` and the time, but there is no finer breakdown yet | Check `app.log` during the live test. The number is shown instantly, only the name arrives later; repeat callers are cached |
| **Company needs a one-time config entry** | The detail request is MiniCRM specific, so stage 2 stays off until `company_request` is in `config.json` (the shipped `config.json` from 0.3.1-beta includes it) | See [Company name settings](#company-name-settings-stage-2). Without it the card simply has no company line |
| **Company field is an assumption for other accounts** | It was confirmed for this MiniCRM system (`BusinessRelated > Name`); another system may name the field differently | The `company id=... -> none ... fields=[...]` log line lists the answer's field paths (names only); set `company_path` to the right one |
| **Company arrives after the name** | A second request (about 120 ms) runs after the name is shown; it is dropped if the call was answered or ended meanwhile | Deliberate, so the name is never delayed |
| **A caller you just added to MiniCRM can show as unknown for up to 5 minutes** | "Not found" results are cached for 5 minutes (found names for 12 hours) | Wait 5 minutes, or quit and restart the app from the tray menu |
| **A name taken from a deal card is a fallback** | When no person card exists, the name comes from the deal's sub-line, and only if all matching cards agree. The layout of that sub-line has not been verified against a real response yet (it is assumed to be in the result's `Content` field) | If the name is missing or wrong, check the `deal fallback: ...` log line (below) and, if needed, set `debug_dump` and look at one dump |
| Only the **first matching person's name** is shown | Deliberate. Other `Person` items for the number are used only to find a company (same name only, at most 3) | - |
| A company is shown only if it is on a profile with the **same name** | `company_same_name` guards against showing a colleague's company | `"company_same_name": false` accepts any profile with that number |
| One **live** call card at a time | A new ringing call replaces the previous live card (a call that was answered or still ringing then has no card any more); missed-call cards are kept | - |
| **Outgoing calls are unverified against a real Bria log** | The outgoing INVITE layout (dialled number in the `To` header, 401/407 challenges) was built from the SIP standard and the `Transmitting to` marker, not from a captured call | Run `python main.py --probe-bria 90`, place an outgoing test call and check `Parser recognised ...: ['ringing','answered','ended']`; keep `bria_probe.txt` if not |
| **"Answered elsewhere" is unverified** | A call picked up on another phone is told apart from a missed call by the `Reason: ... completed elsewhere` header of the CANCEL; whether your PBX sends it is not known | If such calls leave a missed-call card, send the CANCEL lines from `--probe-bria` |
| **Továbbment depends on a setting** (1.1.0) | The PBX sends no Reason when it passes an unanswered call on (verified 2026-11-19); only the ring time tells it from a caller hanging up. Opennetworks passes calls on after ~20.9 s | Set ⚙ Beállítások > Mellékek > Továbbadás to **20 mp** on every PC. A caller who hangs up between 20.0 and 20.9 s is counted as passed on. Which colleague answered in the end is not known yet (planned: Call Companions sharing call ends over the network share, 1.2) |
| **Visszajelzés goes through Formspree** (1.1.0) | `version.FEEDBACK_ENDPOINT` = the author's form (since beta.2); the free plan allows 50 submissions a month. Web3Forms was rejected: its free plan refuses non-browser submissions | Without network the text goes to the clipboard and the e-mail program opens. If Formspree answers 403 / reCAPTCHA, switch reCAPTCHA off in the form's settings. Another endpoint: `"feedback": {"endpoint": "..."}` in the personal `config.json` |
| **Transfer needs `<targetNumber>`** | Bria Enterprise 6.8.8.2 answers `transferCall` with the documented `<target>` with 400 (like an unknown command); with `<targetNumber>` it transfers (verified 2026-11-30, 104 -> 101). Before 1.2.0-beta.1 the app sent `<target>`, so the button stayed hidden | Fixed in 1.2.0-beta.1. Other Bria versions may expect `<target>` again: if `bria api: capability transferCall -> 400` appears, the button is hidden and transfer works only in Bria's own window (`bria_api.transfer` = `"on"` forces the button) |
| **Transfer is "blind"** | Bria accepts the transfer and the card says *ÁTKAPCSOLVA*; if the colleague does not pick up, Bria brings the call back by itself, but the card is already gone | Watch Bria's own window after a transfer to an extension that may be unattended |
| **Hold changed in Bria's own window is not mirrored on the card** | The card learns the hold state only from its own button (each press first asks Bria for the real state, so it never toggles the wrong way) | - |
| **A lost hang-up leaves the in-call card open** | The card closes on the `BYE` found in the Bria log; if the log is rotated or the line is missed, the counter keeps running | Close it with **✕** |
| **Card placement is verified on the build PC only** | The rules come from `tools/placement_probe.py` on the build PC (2 monitors, 150 %). Native Windows notifications of other programs (Teams, Outlook…) are invisible to the window scan, like Bria's toast; Windows stacks them in the same corner | Live test of 0.9.0-rc.2; `app.log` shows every change as `placement: corner|avoid …|above … -> x,y`. If Bria's toast is switched off in Windows, set `"bria_toast": "off"` |
| Cards follow the **primary screen** only | Windows shows its notifications (and Bria's toast) on the primary monitor, so the cards stay there | - |
| Missed-call cards: at most 6, older ones folded (1.1.0) | The stack must fit on the screen | `ui.missed_max`, `ui.missed_full` |
| Needs Bria **Log Level = Verbose** | At lower levels Bria writes no SIP messages | Help > Troubleshooting > Support. Verbose logs grow quickly. The app opens the log only for each read, so Bria can rotate or rename it; rotation has not been tested live |
| **Main window position is best effort** | Windows 11 often reports no position for tray icons, so the window goes to the bottom-right of the usable area of the screen under the cursor (or the primary screen) rather than exactly at the icon | - |
| **Stale-log warning after 30 min** | The Bria health row turns yellow when `Log.txt` has not changed for 30 minutes, which can also happen on a quiet line | Treat it as a hint, not an error |
| Hungarian-centric number handling | `+36`, `06`, `0036`, PBX-prefixed `000 36...` and outside-line `0 06...` (`006...`, 0.10.0-beta.2.1) forms are normalised; other countries are searched as `+<digits>` | - |
| "Glass" effect is translucent only | No acrylic blur yet | - |
| **Visszahívás is off during a call** | What Bria does with a second call while one is live is not tested | Hang up first, or dial in Bria |
| **Call panel: Bria may take the focus** | If Bria brings its own window forward when a call rings, the main window is no longer active and the card appears (by the rule) | Watch the `panel:` log lines in the live test |
| Chrome extension popup is dark only | Every extension change is a new Chrome Web Store review | Planned as extension 1.0.1 (store update); the app ships the new extension version only after the store has published it, otherwise both PCs would show `EXT-OLD` |
| **Unsigned exe and installer** | No code-signing certificate. A setup downloaded with a browser gets a SmartScreen *Windows protected your PC* screen; antivirus may look harder at a new PyInstaller exe | *More info > Run anyway* once. Updates downloaded by the app itself carry no download mark, so they do not trigger SmartScreen. Code-signing is on the roadmap |
| **Update integrity = GitHub account** | The installer is checked against the SHA-256 published in the same release, which catches broken downloads but not a compromised GitHub account | Keep 2FA on the GitHub account; code-signing would add a real publisher check |
| History keeps up to 90 days / 2000 calls | `history.retention_days`, `history.max_rows` | Developer tools > *Híváselőzmények törlése…* clears it |
| No automated tests in the repository | The behaviour was verified with throw-away scripts (a fake MiniCRM server, a stand-in for Qt) and live calls | Planned |

Since 1.0.0-rc.1 the old keys `minicrm.search_url`, `minicrm.parse.*` and `ui.answered_fade_ms` and the packages
`beautifulsoup4` / `lxml` are gone; a personal `config.json` that still has them keeps working (they are ignored).

---

## Installing on a PC (setup .exe)

Nothing has to be installed beforehand: the setup contains the Python runtime, Qt and all assets.

1. Run **`CallCompanion-Setup-<version>.exe`** (from the GitHub release page or a USB stick). If SmartScreen says
   *Windows protected your PC*: **More info > Run anyway** (the file is not code-signed yet).
2. There are no questions: it installs for the current user to `%LOCALAPPDATA%\Programs\CallCompanion` (no admin
   rights), then the last page offers to start the app. The tray icon appears.
3. **Chrome extension, once** (1.0.0): open its [Chrome Web Store page](https://chromewebstore.google.com/detail/hmmimbnglnhilhbakdboepenlfkjgjpj) (unlisted, so only
   this link finds it) and click **Add to Chrome** (*Hozzáadás a Chrome-hoz*). With Chrome sync on, the same Google
   profile on another PC gets it by itself. Log in to MiniCRM in that Chrome. The installer's last page shows the
   link; the main window's **EXT-OFFLINE** state has a *Bővítmény a Chrome Webáruházban* button.
4. **Bria**: *Help > Troubleshooting > Support > Log Level = Verbose*, restart Bria.

What the installer sets up:

| | |
|---|---|
| Program | `%LOCALAPPDATA%\Programs\CallCompanion\CallCompanion.exe` (+ `_internal\`, `config.json`, `extension\`) |
| Autostart | `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Call Companion.lnk` (disable: Win+R `shell:startup`, delete it) |
| Start menu | *Call Companion* (starts the app / opens the main window) (1.0.0: the old *Chrome extension folder* shortcut is removed) |
| Uninstall | *Settings > Apps > Installed apps > Call Companion > Uninstall* (or *Control Panel > Programs and Features*). Removes the program, the shortcuts and downloaded updates; keeps `%LOCALAPPDATA%\CallCompanion` (logs, personal config). Remove the Chrome extension by hand |
| Old autostart | The `HKCU\...\Run\CallCompanion` value from source installs is deleted, so the app never starts twice |

Silent install (e.g. remote): `CallCompanion-Setup-<version>.exe /VERYSILENT /SUPPRESSMSGBOXES`. Silent uninstall:
`"%LOCALAPPDATA%\Programs\CallCompanion\unins000.exe" /VERYSILENT`.

**Settings that survive updates**: every update replaces `config.json` next to the exe. Put personal changes in
`%LOCALAPPDATA%\CallCompanion\config.json` instead (same format, only the keys you change); it is merged on top and never
touched by the installer. Example, to turn automatic updates off on one PC: `{ "update": { "enabled": false } }`.

### Automatic updates

- About 15 s after start, and then every 6 hours, the app asks the GitHub Releases API of
  `dekanyrichard87-bit/call-companion` for the newest release. Pre-releases count (all `0.x-beta` versions are
  published as pre-releases); drafts do not.
- If the newest tag (`v0.5.1-beta`, SemVer order) is newer than the running version, the app downloads
  `CallCompanion-Setup-<version>.exe` in the background to `%LOCALAPPDATA%\CallCompanion\updates` and checks its
  SHA-256 (GitHub's asset digest or the `.sha256` file published next to it). A file that does not match is deleted.
- The update is applied only when **no call is ringing or running and no missed-call card is open**; otherwise it waits
  and retries every 30 s. Then the app starts the installer with `/VERYSILENT` and quits; the installer closes any
  leftover process, replaces the files, and starts the new version. A short tray message confirms it.
- If the same version fails to install twice within 24 hours, the app stops trying and shows a tray message; the
  installer's log is `%LOCALAPPDATA%\CallCompanion\update-install.log`.
- Tray menu **Check for updates** checks at once (and reports "latest version" / errors); its tooltip shows the last
  result. `CallCompanion.exe --check-update` writes a one-line report to `app.log` and exits.
- Only an installed copy updates itself. Running from source or from an unpacked `dist\CallCompanion` folder only logs
  that an update exists.

---

## Building the installer and publishing updates

On the **build PC** (yours) only:

- 64-bit Python 3.11+ with the `py` launcher
- [Inno Setup 6.3+](https://jrsoftware.org/isinfo.php): `winget install JRSoftware.InnoSetup`
- for publishing: GitHub CLI, logged in: `winget install GitHub.cli`, then `gh auth login`

```powershell
.\build.ps1             # -> dist\installer\CallCompanion-Setup-0.5.0-beta.exe (+ .sha256)
.\build.ps1 -Publish    # same, then creates GitHub release v0.5.0-beta with both files (pre-release for -beta)
.\build.ps1 -SkipInstaller   # only dist\CallCompanion\ (portable folder, no Inno Setup needed)
```

If scripts are blocked: `powershell -ExecutionPolicy Bypass -File .\build.ps1`. The script creates `.venv`, installs
`requirements.txt`, runs PyInstaller (`callcompanion.spec`: windowed one-folder build, icon, Windows version info,
`assets\` bundled), adds `config.json` and `extension\`, compiles `installer.iss` with the version from `version.py`, and
writes the SHA-256 file. `-Publish` refuses to run with uncommitted changes (`-Force` overrides) and takes the release
notes from the matching `CHANGELOG.md` section.

**Releasing an update** (the installed PCs pick it up by themselves):

1. Bump `__version__` in `version.py` (e.g. `0.5.1-beta`) and add a `CHANGELOG.md` section `## [0.5.1-beta] - date`.
2. Commit and push.
3. `.\build.ps1 -Publish`

Do not delete or re-tag a published release that PCs have already installed; publish a higher version instead.

### Preview and live test of 1.0.0 (Chrome Web Store extension)

Before publishing: `.venv\Scripts\python status_window.py --ext-offline` - the status card shows **EXT-OFFLINE** with
the *Bővítmény a Chrome Webáruházban* button (opens the store page); check both themes and that the two buttons fit.

After `.\build.ps1 -Publish` (release `v1.0.0`), on both PCs (both already run the store extension):

1. The main window stays green; `app.log` has `extension push (...)` lines and no `local api: extension ... rejected`.
2. *Start menu > Call Companion* no longer has the *Chrome extension folder* shortcut.
3. If `rejected` shows up: an old unpacked copy is still installed in that Chrome - remove it in `chrome://extensions`.

### Preview and live test of 1.0.0-rc.1 (new logo, extension 1.0.0)

Before publishing: `.venv\Scripts\python status_window.py` - the window icon and ⚙ > Névjegy show the new logo
(both themes).

After `.\build.ps1 -Publish` (release `v1.0.0-rc.1`):

1. Tray icon, exe, installer and *Settings > Apps* show the new logo, crisp at 150 %.
2. The main window says **EXT-OLD**: `chrome://extensions` > Call Companion > ↻ once (on both PCs); the toolbar icon is
   the new logo, `app.log` shows `extension version 1.0.0`.
3. The colleague's PC updates by itself.
4. GitHub Pages on (repository *Settings > Pages*), `https://dekanyrichard87-bit.github.io/call-companion/privacy.html`
   opens; then the store upload (`store/listing.md`).

### Chrome Web Store

Everything the store asks for is in the repository: `store/listing.md` (texts field by field, permission
justifications, privacy answers), `store/promo-440x280.png`, `extension/icons/icon128.png`, the privacy policy
`docs/privacy.html` (served by GitHub Pages: repository *Settings > Pages > Deploy from a branch > main / docs*,
address `https://dekanyrichard87-bit.github.io/call-companion/privacy.html`) and the package
`dist\CallCompanion-extension-1.0.0.zip` written by `build.ps1`. Upload it as **Unlisted** in the Developer Dashboard;
the review can take days. **Published 2026-11-17** (unlisted, version 1.0.0 / `1.0.0-rc.1`, id
`hmmimbnglnhilhbakdboepenlfkjgjpj`, [store page](https://chromewebstore.google.com/detail/hmmimbnglnhilhbakdboepenlfkjgjpj)); both PCs switched to it the same day, and 1.0.0 pins its id
(`local_api.extension_id`).

A later extension change: raise `version` in `extension/manifest.json` (the store needs a higher number than
`1.0.0`, e.g. `1.0.1`), upload the new zip, wait for the review, and only then release an app version that ships the
new manifest (the app compares the pushed version with its own copy: `EXT-OLD`). To test the change before upload,
load it unpacked and set `"local_api": {"extension_id": ""}` in `%LOCALAPPDATA%\CallCompanion\config.json` (remove
it afterwards).

---

## Setup and first run

### Requirements

- Windows 10 or 11, Python 3.11+ (for running from source)
- Bria Enterprise 6.x
- Google Chrome with the MiniCRM account logged in
- Packages: `PySide6`, `requests` (see `requirements.txt`)

### 1. Run from source

```powershell
py -3 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

The phone icon appears in the system tray. Hover it for the state. **One click** opens the main window;
`python main.py --show` opens it at start-up. Right-click menu (normal mode): **Állapot**, **Híváselőzmények**,
**Kilépés**. With **Fejlesztői mód** switched on (⚙ Beállítások > Fejlesztői mód) the menu adds *Fejlesztői eszközök*
(with the version), *Teszthívás – bejövő / kimenő*, *MiniCRM újraellenőrzése* and *Frissítések keresése*. Check the
version with `python main.py --version`.

To try only the pop-up (no Bria, no MiniCRM) set `"mock": true` in `config.json` and run
`python main.py --simulate 06301234567`. The simulator in the developer tools does the same without restarting.

### 2. Bria Enterprise

1. In Bria: **Help > Troubleshooting > Support > Log Level = Verbose**, then restart Bria.
2. Nothing needs configuring: the log is found by itself under `%APPDATA%`. The user-specific profile folder (for
   example `104@company.hu` or `default_user`) is a wildcard, and the **most recently written** file wins, so another
   colleague's account on another PC works without edits. Search order: (1) `detectors.bria_log.log_path`, if you set
   an exact file; (2) `log_globs`, default `%APPDATA%\CounterPath Corporation\Bria Enterprise\*\*\Logs\Log.txt`;
   (3) only when (2) matches nothing, `log_globs_fallback`, default `...\*\*\Diagnostic Log\*.log` and
   `...\*\*\Logs\*.log`. If the fallback is used the log says `no file matches ...log_globs; using fallback match <file>`.
   The fallback layouts are not verified against a real Bria: check with step 3.
3. Check it: `python main.py --probe-bria 90`, then ring, answer and hang up within 90 s. The last line must say
   `Parser recognised 3 event(s): ['ringing','answered','ended']`. If not, keep `%LOCALAPPDATA%\CallCompanion\bria_probe.txt`
   (it contains phone numbers; redact before sharing) so the parser can be adapted.
4. With the app running, `app.log` shows `Tailing Bria log: <path> (<encoding>)` and the Bria row in the developer tools
   reads "Log.txt figyelése".

### 2b. Bria call control (hold, transfer, call back)

The card's call buttons (**✓ Felvesz**, **✕ Elutasít**, **✕ Bontás**, **⏸ Tartás**, **↪ Átkapcsolás**) use the Bria
Desktop API, a local secure WebSocket that Bria opens on
`127.0.0.1:9002` (`cpclientapi.softphone.com`). Nothing leaves the PC.

1. The first time the app talks to Bria, **Bria asks for permission**: choose **Allow access always** (the
   *Call Companion* request). That first request usually times out while the prompt waits for you; press the button
   again after allowing. If you clicked *Deny*, re-allow it in Bria's preferences (API / third-party access).
2. Developer tools > **Bria vezérlés ellenőrzése** must answer *Bria válaszol (version) • N folyamatban lévő hívás •
   átkapcsolás elérhető / NEM elérhető ebben a Briában*.
3. Main window > **⚙** > **Mellékek**: **+ Új mellék** (extension number and name, **Mentés**); select a row and
   **✎ Szerkesztés** / **Törlés** (asks first) / ▲ ▼ for the order on the card. The list itself cannot be typed into. Saved per PC in `%LOCALAPPDATA%\CallCompanion\settings.json`.
4. Test: call an internal number, press **⏸ Tartás** (the caller hears Bria's hold), **▶ Folytatás**, then
   **↪ Átkapcsolás** > a colleague. **Transfer is offered only when Bria knows the command**: the app asks Bria 20 s
   after start, when a call rings (if not known yet or older than 30 min) and in the developer check, with a call id
   that does not exist (nothing happens to real calls). A provider-provisioned Bria may have it switched off (see the
   known limits); `bria_api.transfer` = `"on"` / `"off"` overrides the check.

Every action first asks Bria which calls are running and picks the one whose number matches the card (with exactly
one call in Bria, that one). `"bria_api": {"enabled": false}` hides the buttons.

### 3. Chrome extension (pairing)

1. Install it from the [Chrome Web Store page](https://chromewebstore.google.com/detail/hmmimbnglnhilhbakdboepenlfkjgjpj) (*Add to Chrome*); Chrome updates it by itself. Pin the
   extension (puzzle icon > 📌) to see its status icon. (Developing the extension: *Load unpacked* the `extension`
   folder and clear the pin, see [Chrome Web Store](#chrome-web-store).)
2. Log in to MiniCRM in **that Chrome profile**.
3. With the app running, `app.log` shows `extension push (...): N cookies` and the tray tooltip changes to
   *Call Companion – aktív*; the extension row in the developer tools shows the last sync time and the extension
   version. A red `!` on the extension icon means the app is not reachable; the extension keeps retrying, and its
   popup shows the details.
4. Since 1.0.0 the app accepts only the store extension (`local_api.extension_id` =
   `hmmimbnglnhilhbakdboepenlfkjgjpj`); any other extension gets `403` and one log line
   `local api: extension chrome-extension://... rejected`.

The extension needs the `cookies` and `alarms` permissions, host access to `https://r3.minicrm.hu/*`
(cookies, and a content script that only wakes the extension and reads nothing from the page) and to `http://127.0.0.1/*`. It talks only to
`127.0.0.1:48653` (the port must match `config.json`, `extension/background.js` and `extension/popup.js`). No new
permission in 0.9.0 (the badge and popup need none). `build.ps1` also writes `dist\CallCompanion-extension-<ver>.zip`,
the package for a Chrome Web Store upload.

### 4. Test without a real call

From the developer tools: enter a number, pick a scenario, click **Szimulálás**. Or from PowerShell:

```powershell
Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:48653/event?type=ring&number=%2B36301234567&id=t1"
Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:48653/event?type=answer&id=t1"
Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:48653/event?type=end&id=t1&reason=bye"
```

Optional parameters: `dir=out` makes it an outgoing call, and `reason=cancel|bye|rejected|failed|elsewhere` on `type=end`
says how the call ended (without `reason`, an unanswered incoming call counts as missed). The simulator in the developer tools
also has *Kimenő hívás* (outgoing) scenarios, and the tray menu has **Test outgoing call**.

### 5. Standalone build

See [Building the installer and publishing updates](#building-the-installer-and-publishing-updates). For a source
checkout without the installer, `python main.py --install-autostart` / `--remove-autostart` use the per-user `Run`
registry key; the installer removes that key and uses a Startup-folder shortcut instead, so do not combine them.

---

## Configuration reference

`config.py` holds the defaults; `config.json` next to the app overrides them (nested keys are merged). The shipped
`config.json` sets `minicrm.mock = false` and `minicrm.debug_dump = false`.

**`minicrm`**

| Key | Default | Meaning |
|---|---|---|
| `mock` | `true` in code, `false` in shipped `config.json` | `true` = no network, fake caller (UI testing) |
| `cookie_source` | `"extension"` | `extension`, `browser` (reads the browser profile; breaks on Chrome 127+) or `manual` |
| `cookie_header` | `""` | Raw `Cookie` header for `manual` testing |
| `base_url` | `https://r3.minicrm.hu/` | MiniCRM host |
| `system_id` | `"60171"` (built into `crm.py`) | Your MiniCRM system id, the number in the URL |
| `batch_url` | built from the two above | Full override of the search request URL |
| `session_check_url` | `https://r3.minicrm.hu/` | No longer used (1.0.0-rc.2): the session check runs the call's own search |
| `session_probe_term` | `"000000000"` (read by `crm.py`, not in `config.py`) | Number the session check searches for (1.0.0-rc.2; a number with no match keeps the request small) |
| `login_url_hint` | `"login"` | A redirect containing this text means "logged out" |
| `search_variants` | `["{tail9}"]` | Extra number spellings tried after `06...` and `+36...` (`{local}`, `{e164}`, `{digits}`, `{tail9}`) |
| `search_type` | `"Person"` (read by `crm.py`, not in `config.py`) | Type filter of the search request (MiniCRM's *Személy* filter): only person cards are returned. `""` = no filter; the person is then searched for by paging |
| `search_max_pages` | `8` (read by `crm.py`, not in `config.py`) | Upper limit of result pages fetched when paging is needed (1-20) |
| `company_lookup` | `true` (read by `crm.py`, not in `config.py`) | `false` switches stage 2 (the company request) off completely |
| `company_request` | none (read by `crm.py`, not in `config.py`) | Form data of the contact detail request, with `{id}` for the contact id: a JSON object (below) or the raw form text copied from DevTools. **Stage 2 is off while this is empty** |
| `company_path` | `""` (optional) | Exact place of the company in the answer, `>`-separated, `{id}` allowed, e.g. `Rpc/Account/MainInfo/{id} > Body > BusinessRelated > Name`. Empty = automatic search for the field names listed above |
| `company_same_name` | `true` (read by `crm.py`, not in `config.py`) | Only profiles with the same name as the shown caller may supply the company (duplicate profiles). `false` = any profile with the number |
| `warmup` | `true` (read by `crm.py`, not in `config.py`) | Keep one MiniCRM connection warm with a light request |
| `warmup_interval_s` | `30` (minimum `10`) | Seconds between warm-up requests |
| `timeout_s` | `4` | Timeout per MiniCRM request |
| `debug_dump` | `true` in code, `false` in shipped `config.json` | Saves raw MiniCRM responses to `%LOCALAPPDATA%\CallCompanion\last_lookup_<attempt>_p<page>.json`, e.g. `last_lookup_1of3_p1.json` or `last_lookup_deals_p1.json`, plus `last_lookup.json` = the most recent (**contains customer data**) |
| `browsers`, `cookie_domain` | `chrome/edge/firefox`, `minicrm.hu` | Only for `cookie_source = browser` |

#### Company name settings (stage 2)

Add this to the `minicrm` block of `config.json` (it is part of the shipped `config.json` from 0.3.1-beta):

```json
{
  "minicrm": {
    "mock": false,
    "debug_dump": false,
    "company_request": {
      "Requests[0][Method]": "GET",
      "Requests[0][Uri]": "Rpc/Account/MainInfo/{id}",
      "Requests[1][Method]": "GET",
      "Requests[1][Uri]": "Rpc/Account/DetailedInfo/{id}"
    }
  }
}
```

`company_path` is not needed: `BusinessRelated` is found automatically. To adapt the request to another MiniCRM
system: open a contact in MiniCRM with Chrome DevTools (F12) > Network open, find the `Batch` request, and copy its
*Form Data* (**view source**), replacing the contact id with `{id}`. Then watch `app.log` for the `company id=...` lines
(see [troubleshooting](#logs-and-troubleshooting)).

**`local_api`**: `enabled` (`true`), `host` (`127.0.0.1`), `port` (`48653`), `extension_id` (`"hmmimbnglnhilhbakdboepenlfkjgjpj"` since 1.0.0 = only the Chrome Web Store extension; `""` = any extension, for testing an unpacked copy).

**`detectors.bria_log`**: `enabled` (`true`), `log_path` (`""`; optional exact log file or list of files, no search when
set), `log_globs` (see above), `log_globs_fallback` (see above), `incoming_regex` (`incoming from`),
`outgoing_regex` (`Transmitting to`): the markers Bria writes before each SIP message.

**`ui`**

| Key | Default | Meaning |
|---|---|---|
| `margin_px` | `16` | Distance of the cards from the screen edge |
| `placement` | `"auto"` | `auto` = bottom-right corner of the primary work area, stepping left of obstacles (0.9.0); `fixed` = `overlay_position` + offsets, no avoiding (the behaviour before 0.9.0) |
| `avoid_gap_px` | `12` | Gap between the cards and an obstacle |
| `bria_toast` | `"auto"` | `auto` = keep Bria's incoming-call toast area free while an incoming call rings; `off` = Bria's toast is switched off (Windows Settings > Notifications), nothing is reserved |
| `toast_reserve_w` / `toast_reserve_h` | `380` / `230` | Size of that area (logical px from the bottom-right corner of the work area) |
| `avoid_ignore` | `explorer.exe`, `ShellExperienceHost.exe`, `StartMenuExperienceHost.exe`, `SearchHost.exe`, `TextInputHost.exe` | Programs whose windows never count as obstacles |
| `bria_process_regex` | `"(?i)bria"` | Program file name of Bria: its main window is avoided when it overlaps the cards (not when maximised) |
| `overlay_position` | `"bottom_right"` | `fixed` only: corner of the usable screen area (`bottom_right`, `bottom_left`, `top_right`, `top_left`) |
| `offset_x` / `offset_y` | `-380` / `0` | `fixed` only: pixels added to the position; negative = left / up |
| `missed_persistent` | `true` (read by `main.py`, not in `config.py`) | `false` = missed calls fade out like before |
| `missed_max` | `4` (read by `main.py`, not in `config.py`) | Missed-call cards kept at once; the oldest is closed beyond that |
| `missed_close_on_action` | `true` (read by `main.py`, not in `config.py`) | `true` = opening the contact or the Google search closes a missed-call card (after a short confirmation); `false` = only **✕** closes it |
| `end_linger_ms` | `3000` | How long an ended card stays with its outcome (*HÍVÁS BEFEJEZVE* …) before it fades; `0` = at once |

**`history`** (call history, `history.py`)

| Key | Default | Meaning |
|---|---|---|
| `retention_days` | `90` | Calls older than this are deleted at start |
| `max_rows` | `2000` | At most this many calls are kept |

**`bria_api`** (call control from the card, `bria_api.py`)

| Key | Default | Meaning |
|---|---|---|
| `enabled` | `true` | `false` = no call buttons on the card |
| `transfer` | `"auto"` | `"auto"` = show **↪ Átkapcsolás** only if this Bria knows `transferCall`; `"on"` = always; `"off"` = never |
| `host` | `"cpclientapi.softphone.com"` | Host name sent in TLS SNI and the `Host` header |
| `connect_host` | `"127.0.0.1"` | Where the connection goes (no DNS lookup) |
| `port` / `path` | `9002` / `"/counterpath/socketapi/v1"` | Bria's API endpoint |
| `timeout_s` | `3` | Connect and answer timeout |
| `verify_tls` | `false` | Check Bria's certificate (local connection; Bria's embedded certificate may be expired) |

**Files written by the app** (not hand-edited): `%LOCALAPPDATA%\CallCompanion\settings.json` (developer mode,
theme, call in main window, extension list) and `history.db` (call history).

Example, in `%LOCALAPPDATA%\CallCompanion\config.json` (kept by updates; restart the app after editing):

```json
{"ui": {"placement": "fixed", "offset_x": -450}}
```

**`update`** (auto-update, `updater.py`)

| Key | Default | Meaning |
|---|---|---|
| `enabled` | `true` | `false` = never check or update |
| `repo` | `""` = `version.GITHUB_REPO` | GitHub `owner/name` whose Releases are checked |
| `include_prereleases` | `true` | Pre-releases (all `-beta` versions) count as updates |
| `check_interval_h` | `6` | Re-check while running; `0` = only after start |
| `startup_delay_s` | `15` | First check this long after start |
| `asset_regex` | `^CallCompanion-Setup-.+\\.exe$` | Which release asset is the installer |
| `require_checksum` | `true` | Refuse an installer without a SHA-256 to compare against |
| `github_token` | `""` | Only if the repository becomes private (read-only token) |
| `timeout_s` | `15` | Timeout of the GitHub requests |

**Where settings come from**: `config.py` defaults, then `config.json` next to the exe (shipped, replaced by updates),
then `%LOCALAPPDATA%\CallCompanion\config.json` (optional, personal, kept by updates).

**Command line**: `--version`, `--show`, `--simulate NUMBER`, `--probe-bria [SECONDS]`, `--check-update`,
`--install-autostart`, `--remove-autostart` (source checkouts only), `--after-install` (used by the installer).

---

## Logs and troubleshooting

Everything is logged to `%LOCALAPPDATA%\CallCompanion\app.log` (cookies and response contents are never logged).
**Naplómappa megnyitása** in the developer tools opens that folder; the live log view there shows it as it is written.

| You see | Meaning / action |
|---|---|
| `Tailing Bria log: <path> (utf-...)` | The Bria log was found and is being followed |
| `event: ringing +36... (bria-log)` | Detection works for an incoming call |
| `event: ringing +36... (bria-log, out)` | An outgoing call was detected (the number is the dialled one) |
| `event: ended +36... (bria-log, cancel)` | The caller hung up before you answered: a missed-call card appears |
| `event: ended ... (bria-log, elsewhere\|rejected\|failed\|bye)` | Answered on another phone / declined by you / failed / normal hang-up: no missed-call card |
| Outgoing calls show no card | The outgoing INVITE is not recognised: run `--probe-bria` during an outgoing test call (see limits) |
| Every call from a ring group leaves a missed-call card | The PBX does not send `Reason: ... completed elsewhere`: keep the CANCEL lines of `--probe-bria` |
| No `event:` lines during a call | Bria Log Level is not Verbose, or the log path/markers differ: run `--probe-bria` |
| Bria row "Nem található: ..." | The followed log file disappeared: check the Bria profile folder |
| Bria row "Nem található Bria naplófájl (log_globs?)" | The watcher runs but no log file was found under `%APPDATA%\CounterPath Corporation\Bria Enterprise\`: start Bria once (Log Level = Verbose), or set `detectors.bria_log.log_path` to the exact file |
| Bria row "A napló N perce nem változott" | Bria may not be running, or the line is simply quiet |
| `lookup ... no MiniCRM session yet` / card says so | The extension has not pushed cookies yet: open Chrome with MiniCRM logged in; check the extension badge |
| `extension push (startup\|cookies\|heartbeat\|retry\|retry-fast\|poke\|user\|installed): N cookies` | The extension delivered the session (the reason shows what triggered the push; `retry-fast` and `poke` = it was waiting for the app and delivered within seconds of the app starting) |
| `session state: False` / "MiniCRM login needed" card | The MiniCRM session expired: log in again in Chrome. Since 1.0.0-rc.2 the check runs the same search as a call, after every lookup that hit an expired session and at every extension heartbeat (5 min) |
| `lookup for call <id> hit an expired session -> session re-check` | A call's lookup got 401/403; the session is checked at once, the call is looked up again when the session is valid (`relookup (session back) ...`) |
| `session check denied:` / `lookup N/3 denied: HTTP 403 url=... server=... waf=... set-cookie=...; jar: ...` | Who refused the request (a `waf` entry = a firewall in front of MiniCRM) and the cookie names sent (no values) |
| `server tried to set cookie Session@... -> ignored` / `jar drift: ... -> restored` | (1.1.0-beta.3) MiniCRM sent a cookie in an answer; it is ignored, Chrome's cookies are always used |
| `session re-check #N in S s` / `session re-check series ended` | (1.1.0-beta.3) quick re-checks while MiniCRM refuses the session |
| `session cookies: NAME@domain, ... (DUPLICATE: NAME)` | The extension's cookie set changed; `DUPLICATE` = the same cookie name on two domains, the server may get the old one |
| `relookup (row) for call <id> ...1234` | *Újrakeresés a MiniCRM-ben* from the history's right-click menu |
| `session state: None no cookies` | No extension push yet: Chrome closed or extension not loaded |
| `connection warm-up active` / `failing` | The keep-alive request to MiniCRM works / does not work (logged on state changes only) |
| `lookup ... (N ms, warm=True)` | The lookup reused the warm connection |
| `recheck: requested (extension=...)` then `recheck: done minicrm=... extension=...` | The re-check button was pressed and finished |
| `recheck: no result after 8 s` | The session check did not answer in time |
| `developer mode ON` / `off`, `extension list saved: N entries` | Settings changed in the app |
| `theme: start, mode system -> dark`, `theme: mode set to light`, `theme: system changed -> light` | Theme at start, a choice on the Megjelenés page, Windows' app theme changed (in *Rendszer szerint*) |
| `history: pruned N old + M over-limit row(s)` | Old calls removed at start (`history` block) |
| `bria action hold\|transfer for call ...` then `bria api: N call(s) in Bria, match for ...1234 -> <id>` | A card button was pressed; Bria listed its calls and the matching one was found |
| `bria api: holdCall\|resumeCall <id> -> 200`, `bria api: transferCall <id> -> 102: 200` | Bria accepted the action |
| `panel: call <id> in main window (in\|out)`, `panel: window deactivated -> card` | The call showed in the active main window; the window lost the focus and the card took over |
| `callback requested (row\|card) for call <id> ...4567`, `bria api: call 06...4567 -> 200` | Visszahívás pressed; Bria started the call (the form sent is shown: `06...` / `00...`) |
| `callback failed: BRIA-API-...` / `callback ignored: the same number was dialled ...` | Bria refused or is not reachable (tooltip on the row / red line on the card) / a double click within 3 s |
| `bria api: answerCall\|endCall <id> -> 200` | ✓ Felvesz / ✕ Elutasít / ✕ Bontás was accepted by Bria (the card changes when the log reports it) |
| `call <id> declined from the card (log reason ...)` | A call declined with ✕ Elutasít; the reason shows what Bria logged (kept as *Elutasítva*, never as missed) |
| `bria api: capability transferCall -> 400 (not available)` / `-> 200 (available)` | Result of the transfer check: ↪ Átkapcsolás hidden / shown |
| `bria api: <request> <id> -> 4xx body='...'` | Bria refused a request; the body (digits masked) is logged for diagnosis |
| `bria action ... failed: BRIA-API-OFF` | Bria is not running or its API is off (card: *A Bria nem fogad vezérlést*) |
| `BRIA-API-CLOSED` / `BRIA-API-HANDSHAKE` | Bria refused the connection: allow access in Bria's prompt / preferences |
| `BRIA-API-NOCALL` | Bria lists no call with the card's number (several calls at once with a different number format?) |
| `BRIA-API-HTTP ... transferCall -> 4xx` | Bria rejected the transfer: the request format does not match this Bria version (`<targetNumber>`, see known limits), or the extension does not exist |
| `problem report copied to the clipboard (CODE)` | The user pressed **Hibajelentés másolása** |
| `attempt 1/3 term=... type=Person page=1 -> HTTP 200 ... items=1 types={'Person': 1}` | The Person search works and found a person. One `attempt` line per lookup is the normal case. `body keys=[...]` at the end of the line shows whether MiniCRM sends a page or total count |
| `attempt 1/3 ... items=0 types={}` on every spelling, then `attempt deals term=... type=- page=1` | No person has that number; the deal fallback is being tried |
| `type filter 'Person' not applied by MiniCRM (got {...})`, then `paging term=...: N page(s) (...), fetching pages 2-N in parallel` | MiniCRM returned non-Person items despite the filter (or `search_type` is wrong): the paging safety net is looking for the person. Keep the line so `search_type` can be corrected |
| `deal fallback: N non-person item(s), M with the caller's number, K distinct name(s) -> used\|ambiguous\|none` | Result of the deal-card fallback: `used` = the name was taken from the deal cards; `ambiguous` = several different names, shown as unknown; `none` with `M=0` although deals exist = the sub-line layout differs from the assumption (use `debug_dump`) |
| `lookup ... (0 ms, cached)` | The answer came from the cache (found 12 h, not found 5 min) |
| `person item fields=[...] company=from <Field>\|none persons=N` | The first hit's field names (never values). `company=from ...` = the search result itself carried a company (no stage 2 needed). `persons=2` = a duplicate profile exists for the number |
| `company id=50 -> found=True from BusinessRelated (N ms)` | Stage 2 found the company on that profile. `(0 ms, cached)` = from the cache |
| `company id=50 -> none (N ms) fields=[...]` | That profile has no company. The field paths (names only) show where MiniCRM puts data, for choosing `company_path` |
| `company: candidate 2 of 2 had it (id=51)` | The company came from an alternate profile of the same person (duplicate profiles) |
| `company: skipped N candidate(s) with a different name (company_same_name)` | Another profile with the number belongs to someone else and was not used. Set `company_same_name` to `false` to accept it |
| `company id=... fetch failed: network ... / HTTP ... / not JSON / MiniCRM session expired / bad company_request` | The detail request failed; the card keeps the name without a company and the next call retries. `bad company_request` = the JSON/form text in `config.json` is malformed |
| No `company ...` lines at all, but the number is known | Stage 2 is off: `company_request` is missing in `config.json` (or `company_lookup` is `false`) |
| `attempt ... items=N types={...}` but "Ismeretlen hívó" | Results exist but none is a person and the deal fallback found no single name (or the number is not in MiniCRM) |
| `HTTP 404 from .../Batch` | The request URL is wrong: check `system_id` / `batch_url` |
| `unexpected response, not JSON` | MiniCRM returned a page instead of data (login page?): check the session |
| `unrecognised ...` / `unexpected JSON, keys=[...]` | MiniCRM changed its response format: keep the log line and the dump |

---

## Security and privacy

- The local API listens on `127.0.0.1` only. Extension endpoints accept only a `chrome-extension://` origin
  (optionally pinned to your extension id) and a localhost `Host` header; `/event` refuses browser-initiated requests.
- The extension sends the MiniCRM session cookies to the local app only. It does not contact any
  other server.
- Besides the update check (below), the only outside traffic from the app is to `r3.minicrm.hu`: the lookup, the company detail request (stage 2, up to 3
  per call), the session check and the warm-up request
  (about every 30 s while a session exists, carrying your session cookies like any normal MiniCRM request). The Google
  button simply opens a search in your browser.
- Cookie values are never written to the log. The `attempt` lines contain only field names, counts and item types; the one `lookup ...` line per call contains the caller's number and the resolved name. The `person item ...` and `company ...` lines contain contact ids, field names and counts, **never names or company names**.
- **Call history** (since 0.6.0) is saved on the PC in `%LOCALAPPDATA%\CallCompanion\history.db`: numbers, resolved
  names and companies, outcome, talk time, for 90 days / 2000 calls. It never leaves the PC. Clear it in the developer
  tools (*Híváselőzmények törlése…*) or delete the file while the app is not running. The **problem report** contains
  the state of each part and the PC name, no caller data.
- **Bria control** (answer, decline, hang up, hold, transfer and the transfer check) talks only to Bria on `127.0.0.1:9002`; it sends the Bria call id and, for a
  transfer, the extension number.
- `debug_dump` files (including the company detail answers `last_lookup_company_<id>.json`) contain real customer data: keep it `false` except while diagnosing, and delete the dumps afterwards.
- `bria_probe.txt` contains phone numbers and SIP data: redact before sharing.
- **Updates**: the app calls `api.github.com` (release list, no personal data, no token) and downloads the installer from
  GitHub's download servers. The installer runs only after its SHA-256 matches the one published in the release.
  Turn it off with `"update": {"enabled": false}`.

---

## Roadmap

Done in 0.3.0-beta: status window, connection warm-up, extension retry and heartbeat, status
window placement and re-check feedback. Done in 0.3.1-beta: Person-only search with paging and deal-subtext fallbacks
(callers with many deal cards), expiry for cached results, the name / company / number card layout and the company
name in a second stage, including duplicate `Person` profiles. Done in 0.4.0-beta: faster extension sync, persistent
missed-call cards, the in-call duration counter and outgoing-call cards. Done in 0.5.0-beta: one-click installer,
uninstaller and automatic updates from GitHub Releases.

Done on the road to 1.0: **0.6.0-beta** persistent call history, normal / developer mode, plain-language problems,
no double-clicks. **0.7.0-beta** animated card states, linger with the outcome, micro-interactions. **0.8.0-beta** hold
and one-click transfer through the Bria Desktop API, extension list.

**Road to 1.0**

- **0.9.0-rc** (release candidate) in four parts: **rc.1** answer / decline / hang up from the card, transfer shown
  only where Bria offers it, live-test fixes, ownership (done, verified live); **rc.2** dynamic card placement
  (corner first, step aside for Bria's toast / main window and other notifications; done, verified live); **rc.3** call
  history (narrow layout, day groups, date filter, row actions) and the ⚙ settings dialog (safer extension editor,
  Névjegy; done, verified live); **rc.4** Chrome extension 0.9.0 (restart check every 30 s, toolbar icon + status
  popup, version handshake `EXT-OLD`, store package). Transfer UI only once the provider
  enables the command.
- **0.10.0-beta** (UI/UX revision, design approved 2026-11-13): **beta.1** theme system with dark / light /
  system mode (done, verified live); **beta.2** drawn icons, history row buttons, *Visszahívás* (done, verified live); **beta.3** call panel inside
  the active main window, days in the history rows (done, verified live).
- **1.0.0-rc.3**: the card no longer steps aside for a Bria window that other windows cover
  completely (it stayed left of the corner during a call while Bria was behind Adobe Reader).
- **1.0.0-rc.2**: an honest MiniCRM session check (the call's own search), red status and notice when a
  lookup hits an expired session, automatic re-lookup afterwards, 403 diagnostics, right-click *Újrakeresés* on
  unknown numbers in the history.
- **1.0.0-rc.1**: the new app logo everywhere (app, tray, installer, extension, Névjegy), Chrome
  extension 1.0.0 and its Chrome Web Store material (`store/`, privacy page `docs/privacy.html`), clean-up of unused
  settings and packages.
- **1.0.0** (released 2026-11-17): the Chrome extension comes from the Chrome Web Store (published 2026-11-17,
  unlisted) and the app accepts only that one; the extension list and history format are frozen.
- **1.1.0** (beta.3, final pending): withheld numbers, folding missed cards, caller reached, history day bands,
  Visszajelzés, Újdonságok, CANCEL diagnostics, licence preparation; beta.3: MiniCRM session fix (Chrome's cookies
  are never replaced by the server's), quick session re-checks, `MINICRM-INACTIVE`.
- **1.2.0** (this release, beta.1): **↪ Átkapcsolás** works on Bria 6.8.8.2 (`<targetNumber>`), dialled service codes
  shown as typed (`#11`).
- **Later milestone: mobile app** (idea, 2026-11-19): Android could show a caller card for calls on the phone; the open
  question is MiniCRM access without the Chrome extension (the PC app as a relay, or an API key). iOS allows no
  in-call card. Not started.

**After 1.0** (agreed order): extension 1.0.1 with a light popup (store update first); call detection from the Bria
Desktop API instead of the Verbose log; Bria as a hidden engine; the transfer UI if the provider enables it.

Also open (any time before or after 1.0):

1. **Live test** with Bria Enterprise and the Chrome extension on the office PC: detection, lookup timing with warm-up,
   the company line on real calls, and the stale-log warning on a quiet line.
2. **Lookup timing breakdown** in the log (connect / server / parse), if the live test shows the lookup is still slow.
3. **Installer and auto-update** (built in 0.5.0-beta): first real build, install and update cycle on the colleague's
   PC; then code-signing.
4. **Clean-up**: done in 1.0.0-rc.1.

Candidates after that: keeping the last session
encrypted per user so the first call after boot already works, an automated test suite, handling several simultaneous
calls, acrylic blur.

---

## Project layout

```
callcompanion/
  main.py  detectors.py  events.py  local_api.py  crm.py  overlay.py  status_window.py  dev_window.py
  history.py  settings.py  settings_dialog.py  theme.py  icons.py  call_panel.py  bria_api.py  extensions_dialog.py  probe.py  updater.py
  feedback.py  whatsnew.py  licensing.py                                       (1.1.0)
  config.py  config.json  version.py  requirements.txt
  extension/            manifest.json  background.js  content.js
  assets/               app.ico  logo.svg  whatsnew.md (Újdonságok text, 1.1.0)
  tools/                placement_probe.py  bria_transfer_probe.py  bria_capabilities_probe.py  dtmf_transfer_probe.py
                        make_license.py  (not shipped)
  build.ps1  callcompanion.spec  installer.iss
  README.md  CHANGELOG.md  .gitignore
```

Runtime data lives in `%LOCALAPPDATA%\CallCompanion\` (`app.log`, `app.lock`, `history.db`, `settings.json`, optional personal `config.json`, optional `license.key`,
`updates\`, `update-install.log`, optional dumps and probe output).

---

## Versioning and releases

[Semantic Versioning](https://semver.org) with a pre-release label. `0.x` means beta: features and configuration may
still change. `1.0.0` follows the release candidate `0.9.0-rc` (see [Roadmap](#roadmap)). The Chrome extension carries
the same number in `extension/manifest.json` (`version` `1.0.0`, `version_name` `1.0.0-rc.1`; Chrome does not accept
a pre-release label in `version`). It changes only when the extension changes (0.4.0-beta: start-up sync; 0.9.0-rc.4:
restart check, toolbar popup, version handshake; 1.0.0-rc.1: new logo, Chrome Web Store package).

To cut a release: update `version.py`, `CHANGELOG.md` (and `extension/manifest.json` if the extension changed), commit,
push, then `.\build.ps1 -Publish`. It creates the tag `v<version>` on the current commit together with the GitHub
release, and installed copies update to it (see [Building the installer](#building-the-installer-and-publishing-updates)).

See [CHANGELOG.md](CHANGELOG.md) for the history.
