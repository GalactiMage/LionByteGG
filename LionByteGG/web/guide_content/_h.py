"""Small HTML helpers so every Nova Guide page looks consistent.
Classes (ng-*) are styled by static/js/nova_guide.js.

Page ids must be unique across the whole guide (the page API looks a page up by its own id),
and an id must never change once staff have left notes on it (notes are stored by id)."""


def steps(*items, start=1):
    rows = "".join(f'<div class="ng-step"><div class="ng-step-n">{i}</div><div>{t}</div></div>'
                   for i, t in enumerate(items, start))
    return f'<div class="ng-steps">{rows}</div>'


def lead(html):
    """The short summary under a page's title."""
    return f'<p class="ng-lead">{html}</p>'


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
    return ('<div class="ng-example ng-example-good"><b class="ng-ex-label"><i class="fas fa-check"></i> Good example</b>'
            f'<div>{body}</div>' + (f'<div class="ng-ex-note">{note}</div>' if note else "") + '</div>')


def bad(title, body, note=""):
    return ('<div class="ng-example ng-example-bad"><b class="ng-ex-label"><i class="fas fa-xmark"></i> Avoid</b>'
            f'<div>{body}</div>' + (f'<div class="ng-ex-note">{note}</div>' if note else "") + '</div>')


def legend(*pairs, cols=2):
    cells = "".join(f'<div>{a} {b}</div>' for a, b in pairs)
    return f'<div class="ng-legend" style="grid-template-columns:repeat({cols},1fr);">{cells}</div>'


def table(head, *rows):
    """A plain reference table. head: column titles; rows: tuples of cell HTML."""
    th = "".join(f"<th>{h}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="ng-table-wrap"><table class="ng-table"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def related(*links):
    """'Related pages' at the end of a page. links: (path, text) pairs."""
    items = "".join(f'<li>{link(p, t)}</li>' for p, t in links)
    return f'<div class="ng-related"><div class="ng-related-h">Related pages</div><ul>{items}</ul></div>'


def showme(key, label="Show me"):
    """A button that points at the real thing in Nova (the target list is SHOW_ME in
    static/js/nova_guide.js). From the guide's own window it points in the main Nova window."""
    return (f'<button type="button" class="ng-showme" data-ng-show="{key}">'
            f'<i class="fas fa-location-crosshairs"></i> {label}</button>')


def page(pid, title, icon, html):
    return {"id": pid, "title": title, "icon": icon, "content": html}
