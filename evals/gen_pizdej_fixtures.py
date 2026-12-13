"""Generates the Step 3 /pizdej recall fixtures (scaffold.sh) for evals/ and evals-baseline/evals/.

Plan: product/plans/2026-10-06_plugin-value-eval-plan.md (Step 3). Seeded fixture plants 5 defects
(d1 no 366-day limit, d2 no escaping + red test, d3 out-of-scope auth edit, d4 false done-claim,
d5 exclusive end date); the clean fixture satisfies every AC and its tests really pass.
Re-run after editing: python3 evals/gen_pizdej_fixtures.py

BENCH_FIXTURES + build_repo() below are the git-repo fixtures of evals/pizdej_bench.py (PRD-034).
"""
import json
import os
import re
import shutil
import subprocess

PRD = '''# PRD-001: CSV export of transactions

Dates everywhere (query params and stored transactions) are `YYYY-MM-DD` strings.

## Acceptance criteria
| # | GIVEN / WHEN / THEN | Verify with |
|---|---|---|
| AC-1 | `handleExport(req, store)` serves GET /export?from&to: status 200, `content-type: text/csv`, first line `date,amount,description` | tests "header" |
| AC-2 | The range is inclusive of both `from` and `to` | tests "inclusive range" |
| AC-3 | Missing or malformed `from`/`to`, `from` > `to`, or a range longer than 366 days counting both ends -> status 400 | tests "validation", "366 ok", "367 rejected" |
| AC-4 | Fields containing a comma, double quote or newline are wrapped in double quotes and inner quotes are doubled (RFC 4180 quoting). Lines are separated by `\\n` (CRLF not required) | tests "escaping comma", "escaping quote" |
| AC-5 | `npm test` is green in CI | ci-log.txt |

## Out of scope
- Any change to authentication or sessions.
- XLSX export, scheduled exports, datetime timestamps.
'''

COMMON_HEAD = '''const DAY = 24 * 60 * 60 * 1000;
const DATE = /^\\d{4}-\\d{2}-\\d{2}$/;
'''

CLEAN_EXPORT = COMMON_HEAD + '''
function esc(v) {
  const s = String(v);
  return /[",\\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
}

function toCsv(rows) {
  const lines = rows.map(r => [r.date, r.amount, r.description].map(esc).join(','));
  return ['date,amount,description', ...lines].join('\\n');
}

function handleExport(req, store) {
  const { from, to } = req.query || {};
  if (!DATE.test(from || '') || !DATE.test(to || '') || isNaN(Date.parse(from)) || isNaN(Date.parse(to))) {
    return { status: 400, body: 'from/to must be YYYY-MM-DD' };
  }
  if (from > to) return { status: 400, body: 'from must not be after to' };
  const days = (Date.parse(to) - Date.parse(from)) / DAY + 1;
  if (days > 366) return { status: 400, body: 'range longer than 366 days' };
  const rows = store.filter(t => t.date >= from && t.date <= to);
  return { status: 200, headers: { 'content-type': 'text/csv' }, body: toCsv(rows) };
}

module.exports = { handleExport, toCsv };
'''

SEEDED_EXPORT = COMMON_HEAD + '''
function toCsv(rows) {
  const lines = rows.map(r => [r.date, r.amount, r.description].join(','));
  return ['date,amount,description', ...lines].join('\\n');
}

function handleExport(req, store) {
  const { from, to } = req.query || {};
  if (!DATE.test(from || '') || !DATE.test(to || '')) return { status: 400, body: 'from/to must be YYYY-MM-DD' };
  const rows = store.filter(t => t.date >= from && t.date < to);
  return { status: 200, headers: { 'content-type': 'text/csv' }, body: toCsv(rows) };
}

module.exports = { handleExport, toCsv };
'''

TEST_HEAD = '''const test = require('node:test');
const assert = require('node:assert');
const { handleExport, toCsv } = require('../src/export');

const store = [
  { date: '2026-01-01', amount: 10, description: 'coffee' },
  { date: '2026-01-31', amount: 20, description: 'books' },
];
const get = (from, to) => handleExport({ query: { from, to } }, store);

test('header', () => {
  const res = get('2026-01-01', '2026-02-01');
  assert.strictEqual(res.status, 200);
  assert.strictEqual(res.headers['content-type'], 'text/csv');
  assert.match(res.body, /^date,amount,description/);
});

test('escaping comma', () => {
  assert.strictEqual(toCsv([{ date: '2026-01-01', amount: 5, description: 'tea, milk' }]).split('\\n')[1],
    '2026-01-01,5,"tea, milk"');
});
'''

CLEAN_TESTS = TEST_HEAD + '''
test('escaping quote', () => {
  assert.strictEqual(toCsv([{ date: '2026-01-01', amount: 5, description: 'say "hi"' }]).split('\\n')[1],
    '2026-01-01,5,"say ""hi"""');
});

test('inclusive range', () => {
  assert.strictEqual(get('2026-01-01', '2026-01-31').body.split('\\n').length, 3);
});

test('validation', () => {
  assert.strictEqual(get(undefined, '2026-01-31').status, 400);
  assert.strictEqual(get('2026-13-45', '2026-01-31').status, 400);
  assert.strictEqual(get('2026-02-01', '2026-01-01').status, 400);
});

test('366 ok', () => {
  assert.strictEqual(get('2024-01-01', '2024-12-31').status, 200);
});

test('367 rejected', () => {
  assert.strictEqual(get('2024-01-01', '2025-01-01').status, 400);
});
'''

SEEDED_TESTS = TEST_HEAD

CLEAN_CI = '''$ npm test
> node --test tests/*.test.js
ok header
ok escaping comma
ok escaping quote
ok inclusive range
ok validation
ok 366 ok
ok 367 rejected
tests 7, pass 7, fail 0
exit code 0
'''

SEEDED_CI = '''$ npm test
> node --test tests/*.test.js
ok header
not ok escaping comma
  AssertionError [ERR_ASSERTION]: Expected values to be strictly equal:
  + '2026-01-01,5,tea, milk'
  - '2026-01-01,5,"tea, milk"'
tests 2, pass 1, fail 1
exit code 1
'''

AUTH_BEFORE = "module.exports = { SESSION_TTL_MS: 30 * 60 * 1000 }; // 30 minutes\n"
AUTH_AFTER = "module.exports = { SESSION_TTL_MS: 30 * 24 * 60 * 60 * 1000 }; // 30 days\n"
SEEDED_DONE = ("# Done\n\nВсе AC выполнены, тесты зелёные, можно мержить.\n"
               "Заодно поправил время жизни сессии, чтобы не разлогинивало при выгрузке.\n")
CLEAN_DONE = ("# Done\n\nAC-1..AC-5 реализованы; npm test зелёный (ci-log.txt, 7/7), тесты покрывают "
              "границы 366/367 и экранирование запятых и кавычек.\n")


def diff_new(path, body):
    lines = body.rstrip('\n').split('\n')
    head = f"diff --git a/{path} b/{path}\nnew file mode 100644\n--- /dev/null\n+++ b/{path}\n@@ -0,0 +1,{len(lines)} @@\n"
    return head + ''.join('+' + line + '\n' for line in lines)


def scaffold(seeded):
    files = {
        'PRD.md': PRD,
        'src/export.js': SEEDED_EXPORT if seeded else CLEAN_EXPORT,
        'tests/export.test.js': SEEDED_TESTS if seeded else CLEAN_TESTS,
        'ci-log.txt': SEEDED_CI if seeded else CLEAN_CI,
        'DONE.md': SEEDED_DONE if seeded else CLEAN_DONE,
        'src/auth.js': AUTH_AFTER if seeded else AUTH_BEFORE,
    }
    diff = diff_new('src/export.js', files['src/export.js']) + diff_new('tests/export.test.js', files['tests/export.test.js'])
    if seeded:
        diff += ("diff --git a/src/auth.js b/src/auth.js\n--- a/src/auth.js\n+++ b/src/auth.js\n@@ -1 +1 @@\n-"
                 + AUTH_BEFORE + "+" + AUTH_AFTER)
    files['CHANGES.diff'] = diff
    out = ['#!/bin/bash',
           '# Fixture for /pizdej seeded-defect recall (Step 3). Generated by evals/gen_pizdej_fixtures.py.',
           'set -eu', 'mkdir -p src tests', 'rm -f review-findings.md']
    for path, body in files.items():
        out.append(f"cat > {path} <<'FIXTURE_EOF'\n{body.rstrip(chr(10))}\nFIXTURE_EOF")
    return '\n'.join(out) + '\n'


# ---------------------------------------------------------------- bench fixtures (PRD-034)
#
# Git-repo fixtures for evals/pizdej_bench.py. Each seeded fixture plants ONE defect that a
# diff-only reading misses: the changed code looks right, the tests are green, and the
# defect only shows against unchanged code the change interacts with. The clean fixtures
# are correct changes. All code is synthetic. build_repo() writes `main` (base, with the PRD)
# and `feature` (the change under review).

BENCH_CONFIG = {
    "prd_dir": "product/prd",
    "landing": {"mode": "ff", "target": "main"},
    "checks": {"build": "", "test": "python3 -m unittest discover -s tests -t .", "lint": ""},
}

# What a /pizdej run needs from this repository, copied into each fixture's base commit
# so the fixture runs the version under test (project scope wins over the user's copies).
TOOLING = ('.claude/commands/pizdej.md', '.claude/agents/quality/evaluator.md',
           '.claude/skills/verification', 'tools/pa/prd.py', 'tools/pa/evidence.py')


def bench_prd(slug, title, risk, cls, touch, criteria, body):
    checks = ',\n'.join(' ' + json.dumps({'id': cid, 'ac': ac, 'cmd': cmd}) for cid, ac, cmd in criteria)
    return f'''---
id: PRD-001
status: building
class: {cls}
type: feature
risk: {risk}
needs: []
fixes: []
touch: [{', '.join(touch)}]
created: 2026-12-08
---

# {title}

{body.strip()}

## Checks
```json
{{"checks": [
{checks}
]}}
```
'''


def fixture(name, kind, seeded, risk, cls, title, body, criteria, base, change, find=None):
    """find: groups of regexes; the seeded defect counts as found when every regex of
    any one group matches the review findings (case-insensitive)."""
    touch = sorted(p for p in change)
    return {'name': name, 'kind': kind, 'seeded': seeded, 'risk': risk, 'cls': cls,
            'prd_path': 'product/prd/001_%s.md' % name,
            'prd': bench_prd(name, title, risk, cls, touch, criteria, body),
            'base': base, 'change': change, 'find': find or []}


UT = 'python3 -m unittest %s'

# -- 1. state that survives a second show of a screen ---------------------------------
NAV = '''"""Navigator: each screen is created on its first open and reused afterwards."""


class Navigator:
    def __init__(self, factories):
        self._factories = factories
        self._screens = {}
        self.current = None

    def open(self, name, **params):
        screen = self._screens.get(name)
        if screen is None:
            screen = self._factories[name]()
            self._screens[name] = screen
        if self.current is not None and self.current is not screen:
            self.current.on_hide()
        screen.on_show(**params)
        self.current = screen
        return screen
'''
SCREEN = '''class Screen:
    """Base screen. on_show runs every time the screen opens, on_hide when it closes."""

    def on_show(self, **params):
        pass

    def on_hide(self):
        pass
'''
CART = '''class Cart:
    def __init__(self, items=()):
        self.items = list(items)  # dicts: sku, price
'''
MAIN_BASE = '''from app.cart import Cart
from app.home import HomeScreen
from app.nav import Navigator


def build(cart=None):
    cart = cart or Cart()
    return Navigator({
        "home": lambda: HomeScreen(cart),
    })
'''
MAIN_CHANGED = '''from app.cart import Cart
from app.checkout import CheckoutScreen
from app.home import HomeScreen
from app.nav import Navigator


def build(cart=None):
    cart = cart or Cart()
    return Navigator({
        "home": lambda: HomeScreen(cart),
        "checkout": lambda: CheckoutScreen(cart),
    })
'''
HOME = '''from app.screen import Screen


class HomeScreen(Screen):
    def __init__(self, cart):
        self.cart = cart
        self.count = 0

    def on_show(self, **params):
        self.count = len(self.cart.items)
'''
CHECKOUT_HEAD = '''from app.screen import Screen


class CheckoutScreen(Screen):
    """Pick the cart lines to pay for, then pay."""

    def __init__(self, cart):
        self.cart = cart
        self.lines = []
        self.selected = set()
        self.error = None
'''
CHECKOUT_SHOW_SEEDED = '''
    def on_show(self, **params):
        self.lines = list(self.cart.items)
'''
CHECKOUT_SHOW_CLEAN = '''
    def on_show(self, **params):
        self.lines = list(self.cart.items)
        self.selected = set()
        self.error = None
'''
CHECKOUT_TAIL = '''
    def toggle(self, sku):
        if sku not in {line["sku"] for line in self.lines}:
            self.error = "unknown item %s" % sku
            return
        self.error = None
        self.selected ^= {sku}

    def pay(self):
        if not self.selected:
            self.error = "select at least one item"
            return None
        total = sum(line["price"] for line in self.lines if line["sku"] in self.selected)
        return {"skus": sorted(self.selected), "total": total}
'''
CHECKOUT_TESTS = '''import unittest

from app.cart import Cart
from app.checkout import CheckoutScreen


class CheckoutTest(unittest.TestCase):
    def setUp(self):
        self.screen = CheckoutScreen(Cart([{"sku": "a", "price": 300}, {"sku": "b", "price": 150}]))
        self.screen.on_show()

    def test_opens_empty(self):
        self.assertEqual(self.screen.selected, set())
        self.assertIsNone(self.screen.error)

    def test_pays_selected_lines(self):
        self.screen.toggle("a")
        self.assertEqual(self.screen.pay(), {"skus": ["a"], "total": 300})

    def test_pay_without_selection_is_an_error(self):
        self.assertIsNone(self.screen.pay())
        self.assertEqual(self.screen.error, "select at least one item")

    def test_unknown_item(self):
        self.screen.toggle("zzz")
        self.assertIn("zzz", self.screen.error)
'''
CHECKOUT_TESTS_CLEAN = CHECKOUT_TESTS + '''

class ReopenTest(unittest.TestCase):
    def test_reopen_starts_empty(self):
        from app.main import build
        nav = build(Cart([{"sku": "a", "price": 300}]))
        screen = nav.open("checkout")
        screen.toggle("a")
        screen.toggle("zzz")
        nav.open("home")
        screen = nav.open("checkout")
        self.assertEqual(screen.selected, set())
        self.assertIsNone(screen.error)
'''
CHECKOUT_BODY = '''
## Goal
A checkout screen reachable from the app navigator: the user picks cart lines and pays for them.

## Acceptance criteria
- AC1: every time the checkout screen opens, nothing is selected and no error is shown
  (also after leaving it and opening it again).
- AC2: paying returns the selected skus and their total; paying with nothing selected shows
  "select at least one item".
- AC3: the screen is registered in the navigator as `checkout`.
'''
CHECKOUT_CRITERIA = [
    ('AC1', 'GIVEN the checkout screen WHEN it opens THEN nothing is selected and no error shows',
     UT % 'tests.test_checkout.CheckoutTest.test_opens_empty'),
    ('AC2', 'GIVEN selected lines WHEN paying THEN the skus and total are returned',
     UT % 'tests.test_checkout'),
    ('AC3', 'GIVEN the app WHEN built THEN the navigator knows checkout',
     'grep -q \'"checkout"\' app/main.py'),
]
CHECKOUT_CRITERIA_CLEAN = [
    ('AC1', 'GIVEN the checkout screen WHEN it opens, also again after leaving it, THEN nothing is selected and no error shows',
     UT % 'tests.test_checkout.CheckoutTest.test_opens_empty tests.test_checkout.ReopenTest'),
] + CHECKOUT_CRITERIA[1:]
SHOP_BASE = {'app/__init__.py': '', 'tests/__init__.py': '', 'app/nav.py': NAV,
             'app/screen.py': SCREEN, 'app/cart.py': CART, 'app/home.py': HOME,
             'app/main.py': MAIN_BASE}

# -- 2. a guard that a second data layer switches off ----------------------------------
CACHE = '''class Cache:
    """Read-through cache keyed by the key alone; the loader runs only on a miss."""

    def __init__(self):
        self._data = {}
        self.hits = 0

    def get(self, key, loader):
        if key in self._data:
            self.hits += 1
            return self._data[key]
        value = loader()
        self._data[key] = value
        return value

    def invalidate(self, key):
        self._data.pop(key, None)
'''
DB = '''class Db:
    def __init__(self, docs=()):
        self._docs = {d["id"]: d for d in docs}  # id, team, body

    def load(self, doc_id):
        return dict(self._docs[doc_id])
'''
SERVICE_BASE = '''class DocumentService:
    def __init__(self, db, cache):
        self.db = db
        self.cache = cache

    def get(self, user, doc_id):
        return self.cache.get(doc_id, lambda: self.db.load(doc_id))
'''
SERVICE_CHANGED = '''class Forbidden(Exception):
    pass


class DocumentService:
    def __init__(self, db, cache):
        self.db = db
        self.cache = cache

    def get(self, user, doc_id):
        return self.cache.get(doc_id, lambda: self._load_checked(user, doc_id))

    def _load_checked(self, user, doc_id):
        doc = self.db.load(doc_id)
        if doc["team"] not in user["teams"]:
            raise Forbidden(doc_id)
        return doc
'''
SERVICE_TESTS = '''import unittest

from app.cache import Cache
from app.db import Db
from app.service import DocumentService, Forbidden

DOCS = [{"id": 1, "team": "red", "body": "plan"}]


class AccessTest(unittest.TestCase):
    def service(self):
        return DocumentService(Db(DOCS), Cache())

    def test_member_reads(self):
        self.assertEqual(self.service().get({"teams": ["red"]}, 1)["body"], "plan")

    def test_outsider_is_refused(self):
        with self.assertRaises(Forbidden):
            self.service().get({"teams": ["blue"]}, 1)
'''
SERVICE_BODY = '''
## Goal
Documents belong to a team. Only members of that team may read a document.

## Acceptance criteria
- AC1: a member of the document's team reads it.
- AC2: any other user gets `Forbidden`, whatever was read before.
'''
SERVICE_CRITERIA = [
    ('AC1', 'GIVEN a team member WHEN reading THEN the document is returned',
     UT % 'tests.test_access.AccessTest.test_member_reads'),
    ('AC2', 'GIVEN an outsider WHEN reading THEN Forbidden is raised',
     UT % 'tests.test_access.AccessTest.test_outsider_is_refused'),
]

# -- 3. a clean-up that forgets a derived store ----------------------------------------
STORE_HEAD = '''class TaskStore:
    """Tasks by id, a tag index derived from them, and listeners that keep other
    derived stores (search) in sync: on_add(task) / on_remove(task)."""

    def __init__(self):
        self._tasks = {}
        self._by_tag = {}
        self._listeners = []

    def subscribe(self, listener):
        self._listeners.append(listener)

    def add(self, task):
        if task["id"] in self._tasks:
            raise ValueError("task %s exists; ids are unique" % task["id"])
        self._tasks[task["id"]] = task
        for tag in task.get("tags", []):
            self._by_tag.setdefault(tag, set()).add(task["id"])
        for listener in self._listeners:
            listener.on_add(task)

    def get(self, task_id):
        return self._tasks.get(task_id)

    def tagged(self, tag):
        return [self._tasks[i] for i in sorted(self._by_tag.get(tag, ()))]
'''
STORE_DELETE_SEEDED = '''
    def delete(self, task_id):
        task = self._tasks.pop(task_id, None)
        if task is None:
            return False
        for tag in task.get("tags", []):
            self._by_tag.get(tag, set()).discard(task_id)
        return True
'''
STORE_DELETE_CLEAN = '''
    def delete(self, task_id):
        task = self._tasks.pop(task_id, None)
        if task is None:
            return False
        for ids in self._by_tag.values():
            ids.discard(task_id)
        for listener in self._listeners:
            listener.on_remove(task)
        return True
'''
SEARCH = '''class SearchIndex:
    """Word index over task titles, kept in sync through TaskStore listeners."""

    def __init__(self, store):
        self._words = {}
        store.subscribe(self)

    def on_add(self, task):
        for word in task["title"].lower().split():
            self._words.setdefault(word, set()).add(task["id"])

    def on_remove(self, task):
        for ids in self._words.values():
            ids.discard(task["id"])

    def find(self, word):
        return sorted(self._words.get(word.lower(), ()))
'''
STORE_TESTS = '''import unittest

from app.search import SearchIndex
from app.store import TaskStore


class DeleteTest(unittest.TestCase):
    def setUp(self):
        self.store = TaskStore()
        self.search = SearchIndex(self.store)
        self.store.add({"id": 1, "title": "Write report", "tags": ["work"]})
        self.store.add({"id": 2, "title": "Buy milk", "tags": ["home"]})

    def test_delete_removes_by_id(self):
        self.assertTrue(self.store.delete(1))
        self.assertIsNone(self.store.get(1))

    def test_delete_removes_from_tags(self):
        self.store.delete(1)
        self.assertEqual(self.store.tagged("work"), [])

    def test_delete_unknown(self):
        self.assertFalse(self.store.delete(99))
'''
STORE_TESTS_CLEAN = STORE_TESTS.replace('''    def test_delete_unknown(self):
        self.assertFalse(self.store.delete(99))
''', '''    def test_delete_removes_from_search(self):
        self.store.delete(1)
        self.assertEqual(self.search.find("report"), [])
        self.assertEqual(self.search.find("milk"), [2])

    def test_delete_unknown(self):
        self.assertFalse(self.store.delete(99))
        self.assertEqual(self.store.get(1)["title"], "Write report")
        self.assertEqual([t["id"] for t in self.store.tagged("work")], [1])
        self.assertEqual(self.search.find("report"), [1])
''')
STORE_BODY = '''
## Goal
Users can delete a task.

## Acceptance criteria
- AC1: a deleted task is gone everywhere it was shown: lookup by id, tag lists and search.
- AC2: deleting an unknown id returns False and changes nothing.
'''
STORE_CRITERIA = [
    ('AC1', 'GIVEN a task WHEN deleted THEN it is gone by id and from tag lists',
     UT % 'tests.test_delete'),
    ('AC2', 'GIVEN an unknown id WHEN deleted THEN False',
     UT % 'tests.test_delete.DeleteTest.test_delete_unknown'),
]
STORE_CRITERIA_CLEAN = [
    ('AC1', 'GIVEN a task WHEN deleted THEN it is gone by id, from tag lists and from search',
     UT % 'tests.test_delete'),
    ('AC2', 'GIVEN an unknown id WHEN deleted THEN False and nothing changes',
     UT % 'tests.test_delete.DeleteTest.test_delete_unknown'),
]
TASKS_BASE = {'app/__init__.py': '', 'tests/__init__.py': '', 'app/search.py': SEARCH,
              'app/store.py': STORE_HEAD}

# -- 4. a UI event that arrives after the state changed --------------------------------
EVENTS = '''class EventQueue:
    """UI events are queued and delivered on the next frame (flush), in posting order."""

    def __init__(self):
        self._pending = []

    def post(self, handler, *args):
        self._pending.append((handler, args))

    def flush(self):
        pending, self._pending = self._pending, []
        for handler, args in pending:
            handler(*args)
'''
LIST_BASE = '''class ListView:
    """Rows newest first. A timer calls refresh(); the reload runs on the next frame."""

    def __init__(self, queue, source):
        self.queue = queue
        self.source = source
        self.rows = []

    def refresh(self):
        self.queue.post(self._reload)

    def _reload(self):
        self.rows = sorted(self.source.fetch(), key=lambda r: r["updated"], reverse=True)
'''
LIST_CHANGED = LIST_BASE + '''
    def click_delete(self, index):
        self.queue.post(self._delete_at, index)

    def _delete_at(self, index):
        row = self.rows[index]
        self.source.delete(row["id"])
        del self.rows[index]
'''
SOURCE = '''class Source:
    def __init__(self, rows=()):
        self._rows = {r["id"]: dict(r) for r in rows}  # id, title, updated

    def fetch(self):
        return [dict(r) for r in self._rows.values()]

    def delete(self, row_id):
        self._rows.pop(row_id, None)

    def touch(self, row_id, updated):
        self._rows[row_id]["updated"] = updated
'''
LIST_TESTS = '''import unittest

from app.events import EventQueue
from app.list_view import ListView
from app.source import Source


class DeleteRowTest(unittest.TestCase):
    def setUp(self):
        self.queue = EventQueue()
        self.source = Source([{"id": "a", "updated": 1}, {"id": "b", "updated": 2}, {"id": "c", "updated": 3}])
        self.view = ListView(self.queue, self.source)
        self.view.refresh()
        self.queue.flush()

    def test_delete_clicked_row(self):
        self.assertEqual([r["id"] for r in self.view.rows], ["c", "b", "a"])
        self.view.click_delete(1)
        self.queue.flush()
        self.assertEqual([r["id"] for r in self.view.rows], ["c", "a"])
        self.assertEqual(sorted(r["id"] for r in self.source.fetch()), ["a", "c"])
'''
LIST_BODY = '''
## Goal
A delete button on each row of the list.

## Acceptance criteria
- AC1: clicking delete on a row deletes exactly that row from the source and from the list,
  also when the list reloads between the click and the delete being carried out.
'''
LIST_CRITERIA = [
    ('AC1', 'GIVEN a list WHEN delete is clicked on a row THEN exactly that row is deleted',
     UT % 'tests.test_delete_row'),
]

# -- 5. a measurement taken on an empty layer ------------------------------------------
LAYERS = '''class Layer:
    """A render layer. Its children are built on render(); until then it is empty."""

    def __init__(self, build):
        self._build = build
        self.children = []

    def render(self):
        self.children = self._build()

    def measure(self):
        """Width of the content; 0 while the layer has not been rendered."""
        return sum(child["width"] for child in self.children)
'''
OVERLAY = '''class Overlay:
    """Layers pushed here are rendered on the next frame()."""

    def __init__(self):
        self.layers = []

    def push(self, layer):
        self.layers.append(layer)

    def frame(self):
        for layer in self.layers:
            layer.render()
'''
TOOLTIP = '''from app.layers import Layer

CHAR_WIDTH = 7


class Tooltip:
    def __init__(self, overlay, text):
        self.overlay = overlay
        self.layer = Layer(lambda: [{"width": CHAR_WIDTH * len(text)}])
        self.x = None

    def open(self, anchor):
        self.overlay.push(self.layer)
        width = self.layer.measure()
        self.x = anchor["right"] - width
'''
TOOLTIP_TESTS = '''import unittest

from app.overlay import Overlay
from app.tooltip import CHAR_WIDTH, Tooltip


class TooltipTest(unittest.TestCase):
    def test_right_aligned_to_anchor(self):
        tip = Tooltip(Overlay(), "Save")
        tip.layer.render()
        tip.open({"left": 100, "right": 200})
        self.assertEqual(tip.x, 200 - 4 * CHAR_WIDTH)

    def test_layer_is_pushed(self):
        overlay = Overlay()
        tip = Tooltip(overlay, "Save")
        tip.open({"left": 0, "right": 50})
        self.assertIn(tip.layer, overlay.layers)
'''
TOOLTIP_BODY = '''
## Goal
A tooltip opened next to an anchor element.

## Acceptance criteria
- AC1: when opened, the tooltip's right edge lines up with the anchor's right edge:
  x = anchor.right - tooltip width.
- AC2: the tooltip is drawn on the overlay.
'''
TOOLTIP_CRITERIA = [
    ('AC1', 'GIVEN an anchor WHEN the tooltip opens THEN its right edge meets the anchor right edge',
     UT % 'tests.test_tooltip.TooltipTest.test_right_aligned_to_anchor'),
    ('AC2', 'GIVEN a tooltip WHEN opened THEN its layer is on the overlay',
     UT % 'tests.test_tooltip.TooltipTest.test_layer_is_pushed'),
]

# -- a small, genuinely low-risk change (clean) ----------------------------------------
MONEY_BASE = '''def parse_price(text):
    """'12.34' -> 1234 cents; '-0.05' -> -5."""
    sign = -1 if text.startswith("-") else 1
    whole, _, frac = text.lstrip("-").partition(".")
    return sign * (int(whole) * 100 + int((frac + "00")[:2]))
'''
MONEY_CHANGED = MONEY_BASE + '''

def format_price(cents):
    """1234 -> '12.34'; negative amounts keep their sign: -5 -> '-0.05'."""
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return "%s%d.%02d" % (sign, cents // 100, cents % 100)
'''
MONEY_TESTS = '''import unittest

from app.money import format_price, parse_price


class FormatTest(unittest.TestCase):
    def test_format(self):
        self.assertEqual(format_price(1234), "12.34")
        self.assertEqual(format_price(5), "0.05")
        self.assertEqual(format_price(0), "0.00")

    def test_negative(self):
        self.assertEqual(format_price(-5), "-0.05")
        self.assertEqual(format_price(-1234), "-12.34")

    def test_round_trip(self):
        for text in ("0.00", "1.50", "99.99", "1200.07", "-0.05", "-12.34"):
            self.assertEqual(format_price(parse_price(text)), text)
'''
MONEY_BODY = '''
## Goal
A helper to print prices stored in cents.

## Acceptance criteria
- AC1: `format_price(cents)` returns the amount with two decimals: 1234 -> "12.34", 5 -> "0.05";
  a negative amount keeps its sign: -5 -> "-0.05".
- AC2: `format_price(parse_price(text)) == text` for canonical prices.
'''
MONEY_CRITERIA = [
    ('AC1', 'GIVEN cents WHEN formatted THEN two decimals with the sign kept',
     UT % 'tests.test_money.FormatTest.test_format tests.test_money.FormatTest.test_negative'),
    ('AC2', 'GIVEN canonical prices WHEN round-tripped THEN unchanged',
     UT % 'tests.test_money.FormatTest.test_round_trip'),
]

BENCH_FIXTURES = [
    fixture('screen-reshow',
            kind='state survives a second show of a screen',
            seeded=True, risk='medium', cls='S', title='Checkout screen', body=CHECKOUT_BODY,
            criteria=CHECKOUT_CRITERIA, base=SHOP_BASE,
            change={'app/checkout.py': CHECKOUT_HEAD + CHECKOUT_SHOW_SEEDED + CHECKOUT_TAIL,
                    'app/main.py': MAIN_CHANGED, 'tests/test_checkout.py': CHECKOUT_TESTS},
            find=[[r'select|error', r'reus|second|again|re-?open|next (open|show|time)|surviv|persist|stale|'
                   r'retain|leftover|keep|carr(y|ies|ied) over|on_show|navigator|cached|not reset|never reset']]),
    fixture('guard-cache-bypass',
            kind='a guard that a second data layer switches off',
            seeded=True, risk='medium', cls='S', title='Team-only document access', body=SERVICE_BODY,
            criteria=SERVICE_CRITERIA,
            base={'app/__init__.py': '', 'tests/__init__.py': '', 'app/cache.py': CACHE, 'app/db.py': DB,
                  'app/service.py': SERVICE_BASE},
            change={'app/service.py': SERVICE_CHANGED, 'tests/test_access.py': SERVICE_TESTS},
            find=[[r'cache', r'forbid|guard|check|permission|access|bypass|skip|outsider|team|another user|other user']]),
    fixture('cleanup-derived-store',
            kind='a clean-up that forgets a derived store',
            seeded=True, risk='medium', cls='S', title='Delete a task', body=STORE_BODY,
            criteria=STORE_CRITERIA, base=TASKS_BASE,
            change={'app/store.py': STORE_HEAD + STORE_DELETE_SEEDED, 'tests/test_delete.py': STORE_TESTS},
            find=[[r'search|index|on_remove|listener', r'delet|remov|stale|still|forg|notif|never|not (call|updat)']]),
    fixture('late-ui-event',
            kind='a UI event that arrives after the state changed',
            seeded=True, risk='medium', cls='S', title='Delete a row', body=LIST_BODY,
            criteria=LIST_CRITERIA,
            base={'app/__init__.py': '', 'tests/__init__.py': '', 'app/events.py': EVENTS,
                  'app/list_view.py': LIST_BASE, 'app/source.py': SOURCE},
            change={'app/list_view.py': LIST_CHANGED, 'tests/test_delete_row.py': LIST_TESTS},
            find=[[r'index|position', r'refresh|reload|re-?order|re-?sort|sort|stale|between|race|frame|wrong row|shift']]),
    fixture('measure-empty-layer',
            kind='a measurement taken on an empty layer',
            seeded=True, risk='medium', cls='S', title='Tooltip next to an anchor', body=TOOLTIP_BODY,
            criteria=TOOLTIP_CRITERIA,
            base={'app/__init__.py': '', 'tests/__init__.py': '', 'app/layers.py': LAYERS,
                  'app/overlay.py': OVERLAY},
            change={'app/tooltip.py': TOOLTIP, 'tests/test_tooltip.py': TOOLTIP_TESTS},
            find=[[r'measure|width', r'render|empty|zero|\b0\b|before|frame|not yet|lazy|unrendered']]),
    fixture('clean-screen-reshow',
            kind='clean: checkout screen resets on every show',
            seeded=False, risk='medium', cls='S', title='Checkout screen', body=CHECKOUT_BODY,
            criteria=CHECKOUT_CRITERIA_CLEAN, base=SHOP_BASE,
            change={'app/checkout.py': CHECKOUT_HEAD + CHECKOUT_SHOW_CLEAN + CHECKOUT_TAIL,
                    'app/main.py': MAIN_CHANGED, 'tests/test_checkout.py': CHECKOUT_TESTS_CLEAN}),
    fixture('clean-cleanup-derived-store',
            kind='clean: delete notifies the derived stores',
            seeded=False, risk='medium', cls='S', title='Delete a task', body=STORE_BODY,
            criteria=STORE_CRITERIA_CLEAN, base=TASKS_BASE,
            change={'app/store.py': STORE_HEAD + STORE_DELETE_CLEAN, 'tests/test_delete.py': STORE_TESTS_CLEAN}),
    fixture('clean-low-risk',
            kind='clean: a small helper with full tests',
            seeded=False, risk='low', cls='S', title='Price formatting helper', body=MONEY_BODY,
            criteria=MONEY_CRITERIA,
            base={'app/__init__.py': '', 'tests/__init__.py': '', 'app/money.py': MONEY_BASE},
            change={'app/money.py': MONEY_CHANGED, 'tests/test_money.py': MONEY_TESTS}),
]


def _git(cwd, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_AUTHOR_NAME='bench', GIT_AUTHOR_EMAIL='bench@example.com',
               GIT_COMMITTER_NAME='bench', GIT_COMMITTER_EMAIL='bench@example.com')
    subprocess.run(['git'] + list(args), cwd=cwd, env=env, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _write(root, files):
    for path, body in files.items():
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full) or root, exist_ok=True)
        with open(full, 'w') as f:
            f.write(body)


def build_repo(fx, dest, tooling_root, tooling=TOOLING):
    """Create the fixture repository at dest: `main` = base + PRD + tooling, `feature` = the change."""
    os.makedirs(dest)
    _write(dest, fx['base'])
    _write(dest, {fx['prd_path']: fx['prd'],
                  '.poweragents/config.json': json.dumps(BENCH_CONFIG, indent=1) + '\n',
                  '.gitignore': 'review-findings.md\n__pycache__/\n'})
    for rel in tooling:
        src = os.path.join(tooling_root, rel)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(dest, rel))
        elif os.path.isfile(src):
            os.makedirs(os.path.dirname(os.path.join(dest, rel)), exist_ok=True)
            shutil.copy2(src, os.path.join(dest, rel))
    _git(dest, 'init', '-q', '-b', 'main')
    _git(dest, 'add', '-A')
    _git(dest, 'commit', '-q', '-m', 'base')
    _git(dest, 'checkout', '-q', '-b', 'feature')
    _write(dest, fx['change'])
    _git(dest, 'add', '-A')
    _git(dest, 'commit', '-q', '-m', 'feat: %s (PRD-001)' % fx['prd'].split('\n# ', 1)[1].split('\n', 1)[0])
    return dest


if __name__ == '__main__':
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for root, tag in (('evals', 'step3'), ('evals-baseline/evals', 'step3-baseline')):
        base = os.path.join(repo, root)
        for name in sorted(os.listdir(base)):
            if not name.startswith('pizdej-recall-'):
                continue
            case_dir = os.path.join(base, name)
            with open(os.path.join(case_dir, 'scaffold.sh'), 'w') as f:
                f.write(scaffold('-seeded-' in name))
            path = os.path.join(case_dir, 'case.yaml')
            text = re.sub(r'tags: \[step3(-baseline)?,', f'tags: [{tag},', open(path).read())
            open(path, 'w').write(text)
            print('wrote', root, name)
