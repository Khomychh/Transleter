import html


def write_html(pairs: list[dict], path: str, title: str) -> None:
    rows = []
    for i, p in enumerate(pairs, 1):
        src = html.escape(p["src"]).replace("\n", "<br>")
        dst = html.escape(p["dst"]).replace("\n", "<br>")
        rows.append(
            f'''  <div class="row" id="row-{i}" data-i="{i}">
    <div class="num"><a href="#row-{i}">{i}</a></div>
    <div class="src">{src}</div>
    <div class="dst">{dst}</div>
  </div>'''
        )
    body = "\n".join(rows)
    total = len(pairs)

    # Шаблон зі службовими токенами (__TITLE__, __BODY__, __TOTAL__),
    # щоб не подвоювати фігурні дужки в CSS/JS.
    template = r"""<!DOCTYPE html>
<html lang="uk">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root {
    --bg: #fafaf8; --fg: #1a1a1a; --muted: #6b6b6b; --line: #e3e3e3;
    --row-even: #f4f3ef; --panel: #ffffff; --accent: #2563eb;
    --hl: #fff6d6; --mark: #ffe58a; --mark-fg: #000;
    --fs: 17px; --gap: 2rem; --measure: 60ch;
  }
  [data-theme="dark"] {
    --bg: #16161a; --fg: #e8e8e6; --muted: #9a9a9a; --line: #2a2a30;
    --row-even: #1c1c22; --panel: #1f1f26; --accent: #60a5fa;
    --hl: #2b2a1c; --mark: #6b5d1a; --mark-fg: #fff;
  }
  * { box-sizing: border-box; }
  html { scroll-behavior: smooth; }
  body {
    margin: 0; background: var(--bg); color: var(--fg);
    font-family: Georgia, "Times New Roman", serif;
    font-size: var(--fs); line-height: 1.7;
  }

  #progress {
    position: fixed; top: 0; left: 0; height: 3px; width: 0;
    background: var(--accent); z-index: 30; transition: width .1s linear;
  }

  header {
    position: sticky; top: 0; z-index: 20;
    background: var(--panel); border-bottom: 1px solid var(--line);
    padding: .6rem 1.25rem;
  }
  .bar {
    display: flex; align-items: center; gap: .75rem; flex-wrap: wrap;
  }
  header h1 {
    margin: 0; font-size: 1.05rem; font-weight: 600; flex: 1 1 auto;
    min-width: 12ch; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .tools {
    display: flex; align-items: center; gap: .5rem; flex-wrap: wrap;
    font-family: system-ui, sans-serif; font-size: .85rem;
  }
  .tools button, .tools input[type="search"] {
    font: inherit; color: var(--fg); background: transparent;
    border: 1px solid var(--line); border-radius: 7px;
    padding: .3rem .6rem; cursor: pointer;
  }
  .tools button:hover { border-color: var(--accent); }
  .tools input[type="search"] { cursor: text; min-width: 14ch; }
  .count { color: var(--muted); min-width: 7ch; }
  .chk { color: var(--muted); display: inline-flex; align-items: center; gap: .3rem; cursor: pointer; }

  .seg { display: inline-flex; border: 1px solid var(--line); border-radius: 7px; overflow: hidden; }
  .seg button { border: 0; border-radius: 0; padding: .3rem .55rem; }
  .seg button + button { border-left: 1px solid var(--line); }
  .seg button.on { background: var(--accent); color: #fff; }

  .legend {
    font-size: .78rem; color: var(--muted); margin-top: .35rem;
    font-family: system-ui, sans-serif;
  }

  main { max-width: 1400px; margin: 0 auto; padding: 1.5rem 2rem 6rem; }

  .row {
    display: grid; grid-template-columns: 2.5rem 1fr 1fr; gap: var(--gap);
    padding: 1.1rem .5rem; border-bottom: 1px solid var(--line);
    border-radius: 8px; transition: background .12s ease;
    scroll-margin-top: 5rem;
  }
  .row:nth-child(even) { background: var(--row-even); }
  .row:hover { background: var(--hl); }
  .row.pinned { box-shadow: inset 3px 0 0 var(--accent); }
  .row:target { background: var(--hl); box-shadow: inset 3px 0 0 var(--accent); }

  .num { font-size: .8rem; font-family: system-ui, sans-serif; padding-top: .2rem; }
  .num a { color: #b0b0b0; text-decoration: none; }
  .num a:hover { color: var(--accent); }
  .src { color: var(--muted); }
  .dst { color: var(--fg); }
  .src, .dst { max-width: var(--measure); }

  mark.s { background: var(--mark); color: var(--mark-fg); border-radius: 2px; padding: 0 1px; }

  /* Режими колонок */
  body[data-view="src"] .row { grid-template-columns: 2.5rem 1fr; }
  body[data-view="src"] .dst { display: none; }
  body[data-view="src"] .src { color: var(--fg); max-width: 75ch; }
  body[data-view="dst"] .row { grid-template-columns: 2.5rem 1fr; }
  body[data-view="dst"] .src { display: none; }
  body[data-view="dst"] .dst { max-width: 75ch; }

  /* Лише збіги пошуку */
  body.filtering .row:not(.match) { display: none; }

  @media (max-width: 820px) {
    .row { grid-template-columns: 1fr; gap: .75rem; }
    .num { display: none; }
    body[data-view="both"] .src {
      padding-bottom: .75rem; border-bottom: 1px dashed var(--line);
    }
    header h1 { flex-basis: 100%; }
  }

  @media print {
    #progress, header .tools { display: none; }
    header { position: static; }
    .row { break-inside: avoid; }
    body { background: #fff; color: #000; }
  }
</style>
</head>
<body data-view="both">
<div id="progress"></div>
<header>
  <div class="bar">
    <h1>__TITLE__</h1>
    <div class="tools">
      <input id="q" type="search" placeholder="Пошук… ( / )" autocomplete="off" spellcheck="false">
      <span id="qcount" class="count"></span>
      <label class="chk"><input type="checkbox" id="only"> лише збіги</label>
      <div class="seg" role="group" aria-label="Колонки">
        <button data-view="both" class="on">Обидві</button>
        <button data-view="src">Оригінал</button>
        <button data-view="dst">Переклад</button>
      </div>
      <button id="fdec" title="Менший шрифт">A−</button>
      <button id="finc" title="Більший шрифт">A+</button>
      <button id="theme" title="Світла / темна тема">🌙</button>
    </div>
  </div>
  <div class="legend">Ліворуч — оригінал (рос.) · Праворуч — переклад (укр.) · усього рядків: __TOTAL__ · PDF: Ctrl+P → «Зберегти як PDF»</div>
</header>
<main>
__BODY__
</main>

<script>
(function () {
  var KEY = "tt-reader";
  var root = document.documentElement;
  var body = document.body;
  var main = document.querySelector("main");
  var rows = Array.prototype.slice.call(main.querySelectorAll(".row"));

  // --- збереження налаштувань ---
  var prefs = {};
  try { prefs = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) {}
  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(prefs)); } catch (e) {}
  }

  // --- тема ---
  function applyTheme(t) {
    root.setAttribute("data-theme", t);
    document.getElementById("theme").textContent = t === "dark" ? "☀️" : "🌙";
  }
  applyTheme(prefs.theme || "light");
  document.getElementById("theme").addEventListener("click", function () {
    prefs.theme = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    applyTheme(prefs.theme); save();
  });

  // --- розмір шрифту ---
  function applyFont(px) {
    px = Math.max(12, Math.min(28, px));
    prefs.fs = px;
    root.style.setProperty("--fs", px + "px");
  }
  applyFont(prefs.fs || 17);
  document.getElementById("finc").addEventListener("click", function () { applyFont((prefs.fs || 17) + 1); save(); });
  document.getElementById("fdec").addEventListener("click", function () { applyFont((prefs.fs || 17) - 1); save(); });

  // --- режим колонок ---
  function applyView(v) {
    prefs.view = v;
    body.setAttribute("data-view", v);
    Array.prototype.forEach.call(document.querySelectorAll(".seg button"), function (b) {
      b.classList.toggle("on", b.getAttribute("data-view") === v);
    });
  }
  applyView(prefs.view || "both");
  Array.prototype.forEach.call(document.querySelectorAll(".seg button"), function (b) {
    b.addEventListener("click", function () { applyView(b.getAttribute("data-view")); save(); });
  });

  // --- закріплення рядка кліком (не по посиланню-номеру) ---
  rows.forEach(function (r) {
    r.addEventListener("click", function (e) {
      if (e.target.tagName === "A" || window.getSelection().toString()) return;
      r.classList.toggle("pinned");
    });
  });

  // --- смужка прогресу читання ---
  var bar = document.getElementById("progress");
  function onScroll() {
    var h = document.documentElement.scrollHeight - window.innerHeight;
    bar.style.width = (h > 0 ? (window.scrollY / h) * 100 : 0) + "%";
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  // --- пошук з підсвічуванням ---
  var q = document.getElementById("q");
  var qcount = document.getElementById("qcount");
  var only = document.getElementById("only");

  function plural(n) {
    var a = Math.abs(n) % 100, b = a % 10;
    if (a > 10 && a < 20) return "збігів";
    if (b > 1 && b < 5) return "збіги";
    if (b === 1) return "збіг";
    return "збігів";
  }
  function escapeRe(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }

  function clearMarks() {
    main.querySelectorAll("mark.s").forEach(function (m) {
      m.replaceWith(document.createTextNode(m.textContent));
    });
    main.normalize();
  }
  function highlight(term) {
    var re = new RegExp(escapeRe(term), "gi");
    var count = 0;
    var walker = document.createTreeWalker(main, NodeFilter.SHOW_TEXT, null);
    var nodes = [], n;
    while ((n = walker.nextNode())) nodes.push(n);
    nodes.forEach(function (node) {
      var text = node.nodeValue;
      re.lastIndex = 0;
      if (!re.test(text)) return;
      re.lastIndex = 0;
      var frag = document.createDocumentFragment(), last = 0, m;
      while ((m = re.exec(text))) {
        frag.appendChild(document.createTextNode(text.slice(last, m.index)));
        var mk = document.createElement("mark");
        mk.className = "s"; mk.textContent = m[0];
        frag.appendChild(mk);
        last = m.index + m[0].length; count++;
        if (m.index === re.lastIndex) re.lastIndex++;
      }
      frag.appendChild(document.createTextNode(text.slice(last)));
      node.parentNode.replaceChild(frag, node);
    });
    return count;
  }
  function runSearch(scroll) {
    var term = q.value.trim();
    clearMarks();
    rows.forEach(function (r) { r.classList.remove("match"); });
    if (!term) { qcount.textContent = ""; body.classList.remove("filtering"); return; }
    var c = highlight(term);
    rows.forEach(function (r) { if (r.querySelector("mark.s")) r.classList.add("match"); });
    qcount.textContent = c ? c + " " + plural(c) : "немає";
    body.classList.toggle("filtering", only.checked && c > 0);
    if (scroll) {
      var first = main.querySelector("mark.s");
      if (first) first.scrollIntoView({ block: "center" });
    }
  }
  var t = null;
  q.addEventListener("input", function () {
    clearTimeout(t); t = setTimeout(function () { runSearch(false); }, 150);
  });
  q.addEventListener("keydown", function (e) {
    if (e.key === "Enter") { e.preventDefault(); runSearch(true); }
    if (e.key === "Escape") { q.value = ""; runSearch(false); q.blur(); }
  });
  only.addEventListener("change", function () { runSearch(false); });

  // --- гарячі клавіші ---
  document.addEventListener("keydown", function (e) {
    if (e.key === "/" && document.activeElement !== q) { e.preventDefault(); q.focus(); }
  });
})();
</script>
</body>
</html>"""

    doc = (
        template
        .replace("__TITLE__", html.escape(title))
        .replace("__TOTAL__", str(total))
        .replace("__BODY__", body)
    )
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc)