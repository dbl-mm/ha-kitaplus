// KitaPlus-Widget für Scriptable (iPhone, iPad)
// Oben steht groß, was als Nächstes ansteht. Schließtage füllen die Fläche
// korallrot, alle anderen Termine bleiben ruhig. Darunter folgen die weiteren
// Termine, das Schwarze Brett, offene Rückmeldungen und das Essen.
// Antippen eines Beitrags öffnet ihn in der Lesansicht,
// Antippen des übrigen Widgets öffnet die Lesansicht von oben.
//
// Einrichtung: Skript in Scriptable einfügen, einmal in der App starten,
// Adresse und Token eintragen, dann ein Scriptable-Widget auf den
// Home-Bildschirm legen und dieses Skript auswählen.

// Pfad deines KitaPlus-Dashboards, für "In Home Assistant öffnen"
const DASHBOARD_PATH = "lovelace/0";

const KEY_URL = "kitaplus_ha_url";
const KEY_TOKEN = "kitaplus_ha_token";

// Farben: jeweils hell, dunkel
const BG = Color.dynamic(new Color("#F4F7F2"), new Color("#13201C"));
const SURFACE = Color.dynamic(new Color("#E1EAE0"), new Color("#1F2F29"));
const TEXT = Color.dynamic(new Color("#14231D"), new Color("#F1F5EE"));
const MUTED = Color.dynamic(new Color("#4A5E54"), new Color("#A9BBB0"));
const DATE = Color.dynamic(new Color("#7F5200"), new Color("#FFC94D"));
const RULE = Color.dynamic(new Color("#14231D", 0.16), new Color("#F1F5EE", 0.18));
const CLOSED_BG = new Color("#FF8A73");
const CLOSED_TEXT = new Color("#2B0D07");
const PENDING_BG = new Color("#FFC94D");
const PENDING_TEXT = new Color("#2A1E00");

const DATE_WIDTH = 50;
const COLUMN_GAP = 12;
const WEEKDAYS = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];

// ---------- Daten ----------

async function setup() {
  const alert = new Alert();
  alert.title = "Home Assistant verbinden";
  alert.message = "Adresse (z. B. https://….ui.nabu.casa) und Long-Lived Access Token.";
  alert.addTextField("https://…", Keychain.contains(KEY_URL) ? Keychain.get(KEY_URL) : "");
  alert.addSecureTextField("Token", "");
  alert.addAction("Speichern");
  alert.addCancelAction("Abbrechen");
  if ((await alert.presentAlert()) === -1) return false;
  const url = alert.textFieldValue(0).trim().replace(/\/+$/, "");
  const token = alert.textFieldValue(1).trim();
  if (!url || !token) return false;
  Keychain.set(KEY_URL, url);
  Keychain.set(KEY_TOKEN, token);
  return true;
}

// Die Sensoren werden an ihren Attributen erkannt, du musst keine Entity-IDs eintragen.
function pick(states) {
  const data = { posts: [], entries: [], messages: [], pending: [], meals: [] };
  for (const state of states) {
    const a = state.attributes || {};
    if (a.posts && a.posts[0] && "nur_elternbeirat" in a.posts[0]) data.posts = a.posts;
    if (a.entries && a.entries[0] && "schliesstag" in a.entries[0]) data.entries = a.entries;
    if (a.messages && a.messages[0] && "frist" in a.messages[0]) {
      if ("text" in a.messages[0]) data.messages = a.messages;
      else data.pending = a.messages;
    }
    const unknown = state.state === "unknown" || state.state === "unavailable";
    if (a.offered && /heute|today/.test(state.entity_id) && !unknown) {
      // "Anna Essen heute" -> "Anna"
      const name = (a.friendly_name || "Essen").replace(/\s+(essen heute|meal today|today's meal)$/i, "");
      data.meals.push({ name, meal: state.state });
    }
  }
  return data;
}

async function load() {
  const request = new Request(Keychain.get(KEY_URL) + "/api/states");
  request.headers = { Authorization: "Bearer " + Keychain.get(KEY_TOKEN) };
  request.timeoutInterval = 20;
  const body = await request.loadString();
  const status = request.response.statusCode;
  if (status === 401) throw new Error("Token ungültig");
  if (status !== 200) throw new Error("Home Assistant antwortet mit " + status);
  return pick(JSON.parse(body));
}

// ---------- Hilfen ----------

function parseDay(value) {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(value || "");
  return match ? new Date(+match[1], +match[2] - 1, +match[3]) : null;
}

function day(value) {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(value || "");
  return match ? match[3] + "." + match[2] + "." : "";
}

// Tage ab heute (0 = heute), oder null wenn kein Datum erkennbar
function daysFromToday(value) {
  const date = parseDay(value);
  if (!date) return null;
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  return Math.round((date - today) / 86400000);
}

// "Heute", "Morgen" oder "Mi 16.12.", für die Lesansicht
function dayLabel(value) {
  const diff = daysFromToday(value);
  if (diff === 0) return "Heute";
  if (diff === 1) return "Morgen";
  const date = parseDay(value);
  return date ? WEEKDAYS[date.getDay()] + " " + day(value) : "";
}

// Kurzform fürs Widget: "Mi 23.", ab vier Wochen Abstand "14.1."
function shortDay(value) {
  const diff = daysFromToday(value);
  if (diff === 0) return "Heute";
  if (diff === 1) return "Morgen";
  const date = parseDay(value);
  if (!date) return "";
  if (diff > 27) return date.getDate() + "." + (date.getMonth() + 1) + ".";
  return WEEKDAYS[date.getDay()] + " " + date.getDate() + ".";
}

function distance(value) {
  const diff = daysFromToday(value);
  if (diff === null) return "";
  return ["Heute", "Morgen", "Übermorgen"][diff] || "In " + diff + " Tagen";
}

function flat(value) {
  return String(value || "").replace(/\s+/g, " ").trim();
}

function link(params) {
  const base = URLScheme.forRunningScript();
  return base + (base.includes("?") ? "&" : "?") + params;
}

function clock() {
  const formatter = new DateFormatter();
  formatter.dateFormat = "HH:mm";
  return formatter.string(new Date());
}

// KitaPlus setzt das Schließtag-Merkmal nicht immer, deshalb zählt auch der Titel.
function isClosed(entry) {
  return !!entry.schliesstag || /geschlossen|schlie(ß|ss)(tag|ung|zeit)/i.test(entry.titel || "");
}

function upcoming(entries) {
  return entries.filter((e) => {
    const diff = daysFromToday(e.datum);
    return diff === null || diff >= 0;
  });
}

// Fürs Widget: Heutiges verschwindet ab 17 Uhr, Termine mit Uhrzeit eine Stunde danach.
function ahead(entries) {
  const hour = new Date().getHours();
  return upcoming(entries).filter((e) => {
    if (daysFromToday(e.datum) !== 0) return true;
    const hours = (String(e.zeit || "").match(/\d{1,2}(?=:\d{2})/g) || []).map(Number);
    return hour < Math.max(17, ...hours.map((h) => h + 1));
  });
}

// ---------- Darstellung ----------

function line(parent, text, font, color, limit) {
  const element = parent.addText(text);
  element.font = font;
  element.textColor = color;
  element.lineLimit = limit || 0;
  return element;
}

function icon(parent, name, size, color) {
  const symbol = SFSymbol.named(name);
  symbol.applyFont(Font.boldSystemFont(size));
  const image = parent.addImage(symbol.image);
  image.imageSize = new Size(size + 2, size + 2);
  image.tintColor = color;
  return image;
}

// Farben des großen Termins: Schließtag gefüllt, sonst ruhig
function tone(entry) {
  return isClosed(entry)
    ? { bg: CLOSED_BG, text: CLOSED_TEXT, sub: CLOSED_TEXT, date: CLOSED_TEXT }
    : { bg: SURFACE, text: TEXT, sub: MUTED, date: DATE };
}

function heroSub(entry) {
  return [distance(entry.datum), flat(entry.zeit)].filter(Boolean).join(" · ");
}

function weekdayAndNumber(parent, entry, color, size) {
  const date = parseDay(entry.datum);
  if (!date) return;
  line(parent, WEEKDAYS[date.getDay()], Font.boldRoundedSystemFont(12), color, 1);
  line(parent, String(date.getDate()), Font.heavyRoundedSystemFont(size), color, 1);
}

// Nächster Termin als breites Feld (großes Widget)
function addHeroRow(parent, entry) {
  const colors = tone(entry);
  const box = parent.addStack();
  box.centerAlignContent();
  box.backgroundColor = colors.bg;
  box.cornerRadius = 18;
  box.setPadding(9, 12, 9, 12);

  const slot = box.addStack();
  slot.size = new Size(DATE_WIDTH, 0);
  const left = slot.addStack();
  left.layoutVertically();
  weekdayAndNumber(left, entry, colors.date, 32);
  slot.addSpacer();
  box.addSpacer(COLUMN_GAP);

  const right = box.addStack();
  right.layoutVertically();
  const title = line(right, flat(entry.titel), Font.boldRoundedSystemFont(18), colors.text, 2);
  title.minimumScaleFactor = 0.8;
  right.addSpacer(2);
  line(right, heroSub(entry), Font.mediumSystemFont(13), colors.sub, 1);
  box.addSpacer();
}

// Nächster Termin als hohes Feld (kleines und mittleres Widget)
function fillHeroColumn(box, entry, colors) {
  const top = box.addStack();
  top.topAlignContent();
  const date = top.addStack();
  date.layoutVertically();
  weekdayAndNumber(date, entry, colors.date, 40);
  top.addSpacer();
  if (isClosed(entry)) icon(top, "lock.fill", 14, colors.text);
  box.addSpacer();
  const title = line(box, flat(entry.titel), Font.boldRoundedSystemFont(15), colors.text, 2);
  title.minimumScaleFactor = 0.8;
  box.addSpacer(1);
  line(box, heroSub(entry), Font.mediumSystemFont(12), colors.sub, 1);
}

function addEntry(parent, entry, textLines, dateWidth, gap) {
  const row = parent.addStack();
  row.topAlignContent();
  const slot = row.addStack();
  slot.size = new Size(dateWidth || DATE_WIDTH, 0);
  const closed = isClosed(entry);
  const closedText = Color.dynamic(new Color("#A93218"), CLOSED_BG);
  line(slot, shortDay(entry.datum), Font.boldRoundedSystemFont(13), closed ? closedText : DATE, 1);
  slot.addSpacer();
  row.addSpacer(gap || COLUMN_GAP);
  line(row, flat(entry.titel), Font.mediumSystemFont(13), closed ? closedText : TEXT, textLines);
  row.addSpacer();
}

// Feine Linie zwischen zwei Terminen, über die ganze Breite
function addRule(parent, space) {
  parent.addSpacer(space);
  const rule = parent.addStack();
  rule.size = new Size(0, 1);
  rule.backgroundColor = RULE;
  rule.addSpacer();
  parent.addSpacer(space);
}

// Geschätzte Zeilenzahl eines Textes bei gegebener Breite
function linesNeeded(text, fontSize, width) {
  const perLine = Math.max(8, Math.floor(width / (fontSize * 0.5)));
  let count = 0;
  let used = perLine + 1;
  for (const word of flat(text).split(" ")) {
    if (!word) continue;
    if (used + 1 + word.length > perLine) {
      count += Math.ceil(word.length / perLine);
      used = word.length % perLine;
    } else used += 1 + word.length;
  }
  return count;
}

// Verteilt die freien Textzeilen: der neueste Beitrag zuerst, der zweite behält mindestens eine
function shareLines(needs, available) {
  if (needs.length < 2) return [Math.max(1, Math.min(needs[0] || 0, available))];
  const reserve = Math.min(needs[1], available - needs[0] >= 2 ? available - needs[0] : 1);
  const first = Math.max(1, Math.min(needs[0], available - reserve));
  return [first, Math.max(0, Math.min(needs[1], available - first))];
}

function addPost(parent, post, textLines, hideDate, more) {
  const box = parent.addStack();
  box.layoutVertically();
  box.url = link("post=" + encodeURIComponent(post.id));
  const top = box.addStack();
  top.centerAlignContent();
  line(top, flat(post.titel) || "Ohne Titel", Font.boldRoundedSystemFont(14), TEXT, 1);
  top.addSpacer();
  if (!hideDate) {
    const when = (post.nur_elternbeirat ? "Elternbeirat · " : "") + day(post.datum);
    line(top, when, Font.systemFont(11), MUTED, 1);
  }
  if (textLines && flat(post.text)) {
    box.addSpacer(1);
    line(box, flat(post.text), Font.systemFont(12), MUTED, textLines);
    if (more) {
      box.addSpacer(2);
      line(box, "Weiterlesen", Font.boldRoundedSystemFont(12), DATE, 1);
    }
  }
}

function addBoard(parent, posts, linesPerPost, hideDate, more) {
  const box = parent.addStack();
  box.layoutVertically();
  box.backgroundColor = SURFACE;
  box.cornerRadius = 18;
  box.setPadding(10, 12, 10, 12);
  if (!posts.length) {
    const row = box.addStack();
    line(row, "Nichts Neues am Schwarzen Brett", Font.systemFont(12), MUTED, 1);
    row.addSpacer();
  }
  posts.forEach((post, index) => {
    if (index) box.addSpacer(9);
    addPost(box, post, linesPerPost[index], hideDate, more && more[index]);
  });
}

function pendingText(pending, short) {
  const n = pending.length;
  const dates = pending.map((m) => (m.frist || "").slice(0, 10)).filter(Boolean).sort();
  if (short) return (n === 1 ? "Antwort" : n + " Antworten") + (dates.length ? " bis " + day(dates[0]) : " offen");
  return (n === 1 ? "1 Rückmeldung offen" : n + " Rückmeldungen offen")
    + (dates.length ? " bis " + day(dates[0]) : "");

}

function addPending(parent, pending, short) {
  const row = parent.addStack();
  row.centerAlignContent();
  row.backgroundColor = PENDING_BG;
  row.cornerRadius = 14;
  row.setPadding(6, short ? 9 : 12, 6, short ? 9 : 12);
  icon(row, "arrowshape.turn.up.left.fill", 12, PENDING_TEXT);
  row.addSpacer(short ? 5 : 8);
  const text = line(row, pendingText(pending, short), Font.boldRoundedSystemFont(short ? 12 : 13), PENDING_TEXT, 1);
  text.minimumScaleFactor = 0.7;
  row.addSpacer();
}

function mealText(meals) {
  const none = (m) => /^(nichts|kein)/i.test(flat(m.meal));
  if (meals.length && meals.every(none)) {
    return meals.map((m) => m.name).join(", ") + ": heute kein Essen bestellt";
  }
  return meals.map((m) => m.name + ": " + (none(m) ? "kein Essen" : flat(m.meal))).join(" · ");
}

function noEntries(parent) {
  line(parent, "Keine Termine", Font.boldRoundedSystemFont(16), TEXT, 1);
}

function smallWidget(widget, data, entries) {
  widget.setPadding(14, 14, 13, 14);
  if (!entries.length) {
    noEntries(widget);
    widget.addSpacer();
  } else {
    const colors = tone(entries[0]);
    widget.backgroundColor = isClosed(entries[0]) ? CLOSED_BG : BG;
    fillHeroColumn(widget, entries[0], colors);
  }
  if (data.pending.length) {
    widget.addSpacer(7);
    addPending(widget, data.pending, true);
  }
}

function mediumWidget(widget, data, entries) {
  widget.setPadding(12, 12, 12, 12);
  const columns = widget.addStack();
  const leftWidth = Math.round(widgetSize().width * 0.36);
  if (entries.length) {
    const colors = tone(entries[0]);
    const left = columns.addStack();
    left.layoutVertically();
    left.size = new Size(leftWidth, 0);
    left.backgroundColor = colors.bg;
    left.cornerRadius = 18;
    left.setPadding(10, 12, 10, 10);
    fillHeroColumn(left, entries[0], colors);
    columns.addSpacer(COLUMN_GAP);
  }

  const right = columns.addStack();
  right.layoutVertically();
  right.addSpacer(3);
  const post = data.posts[0];
  const textWidth = widgetSize().width - 24 - (entries.length ? leftWidth + COLUMN_GAP : 0);
  const need = post ? linesNeeded(post.text, 12, textWidth - 24) : 0;
  // Bei langen Beiträgen macht der zweite Folgetermin Platz für Text
  const rest = entries.slice(1, need > 2 && !data.pending.length ? 2 : 3);
  if (!entries.length) noEntries(right);
  let used = entries.length ? 3 : 24;
  rest.forEach((entry, index) => {
    if (index) addRule(right, 4);
    addEntry(right, entry, 3, 46, 8);
    used += (index ? 9 : 0) + 16 * Math.min(3, linesNeeded(entry.titel, 13, textWidth - 54));
  });
  if (data.pending.length) {
    right.addSpacer();
    addPending(right, data.pending, true);
  } else {
    right.addSpacer(rest.length ? null : 6);
    const free = Math.floor((widgetSize().mediumHeight - 24 - used - 8 - 38) / 15);
    addBoard(right, data.posts.slice(0, 1), [Math.max(1, Math.min(free, need))], true);
  }
}

// Ungefähre Widgetgrößen in Punkten je Displaybreite
function widgetSize() {
  const screen = Device.screenSize();
  const width = Math.min(screen.width, screen.height);
  if (width >= 700) return { width: 340, height: 340, mediumHeight: 155 };
  if (width >= 428) return { width: 364, height: 382, mediumHeight: 170 };
  if (width >= 414) return { width: 360, height: 376, mediumHeight: 169 };
  if (width >= 402) return { width: 350, height: 364, mediumHeight: 164 };
  if (width >= 390) return { width: 338, height: 354, mediumHeight: 158 };
  if (screen.height >= 780) return { width: 329, height: 345, mediumHeight: 155 };
  return { width: 321, height: 324, mediumHeight: 148 };
}

function largeWidget(widget, data, entries) {
  widget.setPadding(14, 14, 13, 14);
  const size = widgetSize();
  const inner = size.width - 28 - 24;
  const titleWidth = inner - DATE_WIDTH - COLUMN_GAP;
  const posts = data.posts.slice(0, 2);
  const needs = posts.map((post) => linesNeeded(post.text, 12, inner));
  const wanted = needs.reduce((sum, n) => sum + n, 0);

  if (entries.length) addHeroRow(widget, entries[0]);
  else {
    const row = widget.addStack();
    row.setPadding(4, 12, 0, 12);
    noEntries(row);
  }

  // Wie viele Textzeilen bleiben, wenn so viele Folgetermine gezeigt werden?
  const heroHeight = entries.length
    ? (linesNeeded(entries[0].titel, 18, titleWidth) > 1 ? 80 : 68) : 28;
  const freeLines = (count) => {
    let height = size.height - 27 - heroHeight - 22 - 10;
    entries.slice(1, 1 + count).forEach((entry, index) => {
      height -= (index ? 11 : 10) + 16 * Math.min(2, linesNeeded(entry.titel, 13, titleWidth));
    });
    if (data.pending.length) height -= 36;
    height -= 20 + posts.length * 18 + (posts.length > 1 ? 9 : 0);
    return Math.floor(height / 15);
  };
  // Lange Beiträge verdrängen Folgetermine, zwei bleiben stehen (bei wenig Platz einer)
  const keep = size.height < 340 || data.pending.length ? 1 : 2;
  let count = Math.min(3, Math.max(0, entries.length - 1));
  while (count > keep && freeLines(count) < Math.min(wanted, 7)) count -= 1;

  const rest = entries.slice(1, 1 + count);
  if (rest.length) {
    const list = widget.addStack();
    list.layoutVertically();
    list.setPadding(10, 12, 0, 12);
    rest.forEach((entry, index) => {
      if (index) addRule(list, 5);
      addEntry(list, entry, 2);
    });
  }

  widget.addSpacer(entries.length ? null : 12);
  const free = Math.max(posts.length, freeLines(count));
  let share = shareLines(needs, free);
  let more = share.map((n, index) => n < needs[index]);
  if (more[0] && free > 3) {
    // Der Hinweis "Weiterlesen" braucht selbst eine Zeile
    share = shareLines(needs, free - 1);
    more = [true, false];
  } else more = [];
  addBoard(widget, posts, share, false, more);
  if (!entries.length) widget.addSpacer();

  if (data.pending.length) {
    widget.addSpacer(8);
    addPending(widget, data.pending);
  }

  const foot = widget.addStack();
  foot.setPadding(8, 12, 0, 12);
  if (data.meals.length) line(foot, mealText(data.meals), Font.systemFont(11), MUTED, 1);
  foot.addSpacer();
  line(foot, "Stand " + clock(), Font.systemFont(11), MUTED, 1);
}

function buildWidget(data, family) {
  const widget = new ListWidget();
  widget.backgroundColor = BG;
  widget.url = link("view=all");
  widget.refreshAfterDate = new Date(Date.now() + 30 * 60 * 1000);
  const entries = ahead(data.entries);
  if (family === "small") smallWidget(widget, data, entries);
  else if (family === "large" || family === "extraLarge") largeWidget(widget, data, entries);
  else mediumWidget(widget, data, entries);
  return widget;
}

function errorWidget(message) {
  const widget = new ListWidget();
  widget.backgroundColor = BG;
  line(widget, "KitaPlus", Font.boldRoundedSystemFont(16), TEXT, 1);
  widget.addSpacer(4);
  line(widget, message, Font.systemFont(12), MUTED, 4);
  return widget;
}

// ---------- Ansicht in der App ----------

// Scrollbare Lesansicht mit allen Texten komplett, springt auf den angetippten Beitrag
function escapeHtml(value) {
  return String(value || "").replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

async function showReader(data, focusId) {
  const body = (text) => escapeHtml(text).replace(/\n/g, "<br>");
  const article = (id, title, meta, text, extra, closed) =>
    '<article id="p' + escapeHtml(id) + '"' + (closed ? ' class="closed"' : "") + "><h2>"
    + escapeHtml(title || "Ohne Titel") + "</h2>"
    + (meta ? "<time>" + escapeHtml(meta) + "</time>" : "")
    + (text ? "<p>" + body(text) + "</p>" : "")
    + (extra ? '<p class="extra">' + escapeHtml(extra) + "</p>" : "") + "</article>";

  const files = (item) => {
    const names = (item.attachments || []).map((file) => file.name).filter(Boolean);
    return names.length ? "Anhang: " + names.join(", ") : "";
  };

  let html = "";
  if (data.pending.length) {
    html += "<h1>Offene Rückmeldungen</h1>";
    for (const message of data.pending) {
      html += article("r" + message.id, message.titel, message.frist ? "Frist " + day(message.frist) : "", "", "");
    }
  }
  html += "<h1>Schwarzes Brett</h1>";
  for (const post of data.posts) {
    const meta = day(post.datum) + (post.nur_elternbeirat ? " · Elternbeirat" : "");
    html += article(post.id, post.titel, meta, post.text, files(post));
  }
  const entries = upcoming(data.entries);
  if (entries.length) {
    html += "<h1>Termine</h1>";
    for (const entry of entries) {
      html += article("e" + entry.datum + entry.titel, entry.titel,
        dayLabel(entry.datum) + (entry.zeit ? " · " + entry.zeit : ""), entry.beschreibung, "", isClosed(entry));
    }
  }
  if (data.messages.length) {
    html += "<h1>Postfach</h1>";
    for (const message of data.messages) {
      html += article("m" + message.id, message.titel, day(message.datum), message.text, files(message));
    }
  }
  html += '<a class="ha" href="homeassistant://navigate/' + DASHBOARD_PATH + '">In Home Assistant öffnen</a>';

  const css = ":root{--bg:#F4F7F2;--s:#E1EAE0;--t:#14231D;--m:#4A5E54;--d:#7F5200}"
    + "@media(prefers-color-scheme:dark){:root{--bg:#13201C;--s:#1F2F29;--t:#F1F5EE;--m:#A9BBB0;--d:#FFC94D}}"
    + "body{font:17px/1.4 -apple-system,sans-serif;margin:0;padding:16px 16px 48px;color:var(--t);background:var(--bg)}"
    + "h1,h2{font-family:ui-rounded,-apple-system,sans-serif}"
    + "h1{font-size:22px;margin:28px 0 10px}h1:first-of-type{margin-top:4px}"
    + "article{background:var(--s);border-radius:18px;padding:12px 16px;margin-bottom:10px;scroll-margin-top:12px}"
    + "h2{font-size:18px;line-height:1.25;margin:0 0 2px}time{font-size:14px;color:var(--m)}"
    + "p{margin:8px 0 0;overflow-wrap:anywhere}.extra{font-size:14px;color:var(--m)}"
    + ".closed{background:#FF8A73;color:#2B0D07}.closed time{color:#2B0D07}"
    + ".ha{display:block;margin-top:24px;padding:12px;text-align:center;font-weight:600;color:var(--d)}";

  const script = "window.onload=function(){var e=document.getElementById('p'+"
    + JSON.stringify(String(focusId || "")).replace(/</g, "\\u003c") + ");if(e)e.scrollIntoView();};";

  const page = '<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>'
    + css + "</style>" + html + "<script>" + script + "</script>";

  const web = new WebView();
  await web.loadHTML(page);
  await web.present(true);
}

// ---------- Start ----------

async function main() {
  const query = args.queryParameters || {};
  const configured = Keychain.contains(KEY_URL) && Keychain.contains(KEY_TOKEN);

  if (config.runsInWidget) {
    let widget;
    if (!configured) {
      widget = errorWidget("Skript einmal in Scriptable öffnen und einrichten.");
    } else {
      try {
        widget = buildWidget(await load(), config.widgetFamily);
      } catch (error) {
        widget = errorWidget(error.message);
      }
    }
    Script.setWidget(widget);
    return;
  }

  if (!configured && !(await setup())) return;
  try {
    const data = await load();
    if (query.post) await showReader(data, query.post);
    else if (query.view) await showReader(data);
    else {
      await buildWidget(data, "large").presentLarge();
      await showReader(data);
    }
  } catch (error) {
    const alert = new Alert();
    alert.title = "Verbindung fehlgeschlagen";
    alert.message = error.message;
    alert.addAction("Zugangsdaten ändern");
    alert.addCancelAction("Schließen");
    if ((await alert.presentAlert()) === 0) await setup();
  }
}

await main();
Script.complete();
