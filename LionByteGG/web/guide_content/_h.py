"""Small HTML helpers so every Nova Guide page looks consistent.
Classes (ng-*) are styled by static/js/nova_guide.js."""


def steps(*items, start=1):
    rows = "".join(f'<div class="ng-step"><div class="ng-step-n">{i}</div><div>{t}</div></div>'
                   for i, t in enumerate(items, start))
    return f'<div class="ng-steps">{rows}</div>'


def tip(html, icon="fa-lightbulb"):
    return f'<div class="ng-callout ng-callout-info"><i class="fas {icon}"></i><div>{html}</div></div>'


def warn(html, icon="fa-triangle-exclamation"):
    return f'<div class="ng-callout ng-callout-warn"><i class="fas {icon}"></i><div>{html}</div></div>'


def fix(problem, answer, icon="fa-circle-question"):
    return (f'<div class="ng-fix"><div class="ng-fix-problem"><i class="fas {icon}"></i> {problem}</div>'
            f'<div class="ng-fix-answer">{answer}</div></div>')


def link(path, text):
    return f'<a data-ng-link="{path}">{text}</a>'


def good(title, body, note=""):
    return (f'<div class="ng-example ng-example-good"><b>✅ Good example</b><div>{body}</div>'
            + (f'<div style="font-size:12.5px;color:var(--text-muted);margin-top:6px">{note}</div>' if note else "") + '</div>')


def bad(title, body, note=""):
    return (f'<div class="ng-example ng-example-bad"><b>❌ Bad example</b><div>{body}</div>'
            + (f'<div style="font-size:12.5px;color:var(--text-muted);margin-top:6px">{note}</div>' if note else "") + '</div>')


def legend(*pairs, cols=2):
    cells = "".join(f'<div>{a} {b}</div>' for a, b in pairs)
    return f'<div class="ng-legend" style="grid-template-columns:repeat({cols},1fr);">{cells}</div>'


def page(pid, title, icon, html):
    return {"id": pid, "title": title, "icon": icon, "content": html}
