"""Patch index.html to add legend and show it after analysis in app.js."""
import pathlib

HTML = pathlib.Path("d:/DFPT/pwa/index.html")
content = HTML.read_text(encoding="utf-8")

OLD_H = ('    <div id="reader-status" class="muted small-text hidden" style="text-align:center;margin-top:8px;"></div>\n'
         '    <div id="reader-rendered" class="reader-rendered"></div>\n'
         '  </main>')
NEW_H = ('    <div id="reader-status" class="muted small-text hidden" style="text-align:center;margin-top:8px;"></div>\n'
         '    <div class="reader-legend hidden" id="reader-legend">\n'
         '      <span class="reader-legend-new">New word (tap to explore)</span>\n'
         '      <span class="reader-legend-known">Known word (tap to replay)</span>\n'
         '    </div>\n'
         '    <div id="reader-rendered" class="reader-rendered"></div>\n'
         '  </main>')
assert OLD_H in content, "HTML pattern not found"
content = content.replace(OLD_H, NEW_H, 1)
HTML.write_text(content, encoding="utf-8")
print("index.html patched ok")

# Also patch app.js to show legend after analysis
APP_JS = pathlib.Path("d:/DFPT/pwa/app.js")
js = APP_JS.read_text(encoding="utf-8")

OLD_JS = "    renderReaderWords();\n    statusEl.classList.add(\"hidden\");"
NEW_JS = ('    renderReaderWords();\n'
          '    statusEl.classList.add("hidden");\n'
          '    const legendEl = document.getElementById("reader-legend");\n'
          '    if (legendEl) legendEl.classList.remove("hidden");')
assert OLD_JS in js, "JS pattern not found"
js = js.replace(OLD_JS, NEW_JS, 1)
APP_JS.write_text(js, encoding="utf-8")
print("app.js legend patch ok")
