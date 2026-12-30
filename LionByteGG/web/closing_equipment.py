"""Equipment still out at closing goes on the closer's task list.

From LEAD_MINUTES before today's closing time, every open checkout (a student's, or
equipment pulled for arena use) becomes one task under "Before you clock out" on each
clocked-in closer's My Shift. It's required, so the closer can't clock out in Nova
until each one is dealt with:

- the item is checked back in: its task ticks itself off ("Returned");
- the closer ticks it by hand (say the student already left): Nova adds a note to the
  checkout saying so, and ticks the same task off for any other closer on shift.

Nothing here contacts the student. Staff follow up by hand. The bell notification after
closing (nova/ggleap.py) stays as the directors' backup.

No Flask imports, so it can be tested against copies of the databases.
"""
import equipment_db
import shift_track_db

LEAD_MINUTES = 30
TEXT_MAX = 300


def task_text(c):
    qty = int(c.get("quantity") or 0)
    item = (c.get("item_name") or "Equipment").strip()
    if c.get("checkout_type") == "arena":
        why = (c.get("purpose") or "").strip() or "no reason given"
        text = f"Put back equipment pulled for arena use: {qty}× {item} ({why}). Check it back in on the Equipment page."
    else:
        who = (c.get("checked_out_to") or "someone").strip()
        held = ", their ID is at the desk" if c.get("id_held") and not c.get("id_returned_at") else ""
        text = (f"Equipment still out: {qty}× {item} ({who}{held}). Get it back and check it in. "
                f"If you can't, check this off and Nova notes it on the checkout for a director.")
    return text[:TEXT_MAX]


def sync(now_ms, close_ms, today):
    """Called every few seconds by Nova's background loop.
    now_ms / close_ms: epoch ms (close_ms None = closed today); today: local YYYY-MM-DD."""
    pending = shift_track_db.open_equipment_tasks()
    adding = bool(close_ms) and now_ms >= close_ms - LEAD_MINUTES * 60 * 1000
    if not pending and not adding:
        return {"added": 0, "returned": 0}
    out = equipment_db.get_active_checkouts()
    still_out = {c["id"] for c in out}
    returned = 0
    for t in pending:
        if t["checkout_id"] not in still_out:
            returned += shift_track_db.finish_checkout_tasks(t["checkout_id"], "Returned")
    added = 0
    if adding and out:
        items = [(c["id"], task_text(c)) for c in sorted(out, key=lambda c: c.get("checked_out_at") or "")]
        for s in shift_track_db.open_sessions_for("closer", today):
            added += shift_track_db.add_equipment_tasks(s["id"], items)
    return {"added": added, "returned": returned}


def on_task_ticked(task, worker_name):
    """A closer ticked an equipment task by hand."""
    co_id = task.get("checkout_id")
    if not co_id or not task.get("done"):
        return
    if any(c["id"] == co_id for c in equipment_db.get_active_checkouts()):
        equipment_db.add_checkout_note(co_id, f"Still out at closing. {worker_name} checked it off on their closing tasks.",
                                       worker_name or "Closer")
    shift_track_db.finish_checkout_tasks(co_id, worker_name or "Closer", except_task_id=task.get("id"))
