// FILE | Tes JavaScript untuk pemuatan Dashboard dan penanganan error

// Exercise asynchronous loading, stale data, retry, and empty states.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const script = fs.readFileSync(path.join(__dirname, '../static/js/dashboard.js'), 'utf8');
const counts = { total: 4, to_do: 2, in_progress: 1, done: 1, overdue: 1, updated_at: '2026-11-02T12:00:00Z' };
const settle = () => new Promise(resolve => setImmediate(resolve));

// BAGIAN | Simulasi DOM dan respons API
function environment(initial = counts, { motion = false, reduced = false } = {}) {
    const nodes = new Map();
    const classes = new Set();
    const redirects = [];
    const events = {};
    const calls = [];
    const frames = new Map();
    let frameId = 0;
    let resolveRequest;
    const dashboard = {
        dataset: { endpoint: '/api/dashboard/stats' },
        classList: { add: key => classes.add(key), remove: key => classes.delete(key), toggle: (key, value) => value ? classes.add(key) : classes.delete(key) },
        querySelector(selector) {
            if (!nodes.has(selector)) nodes.set(selector, {
                textContent: '—', hidden: false, disabled: true, style: {}, attributes: {},
                setAttribute(key, value) { this.attributes[key] = value; },
                replaceChildren(...children) { this.children = children; },
                addEventListener(key, handler) { this[key] = handler; },
            });
            return nodes.get(selector);
        },
    };
    let next = initial;
    let failure = false;
    let httpStatus = 200;
    const context = vm.createContext({
        Intl, Date,
        document: {
            querySelector: () => dashboard,
            createElement: () => ({
                children: [],
                append(...children) { this.children.push(...children); },
                setAttribute() {},
            }),
        },
        window: {
            location: { assign: url => redirects.push(url) },
            addEventListener: (key, handler) => { events[key] = handler; },
            matchMedia: () => ({ matches: reduced }),
            requestAnimationFrame: motion ? callback => { frames.set(++frameId, callback); return frameId; } : undefined,
            cancelAnimationFrame: id => frames.delete(id),
        },
        requestJSON: async endpoint => {
            calls.push(endpoint);
            await new Promise(resolve => { resolveRequest = resolve; });
            if (failure) throw new Error('Network failure');
            return { response: { status: httpStatus, ok: httpStatus === 200 }, result: { success: httpStatus === 200, data: next } };
        },
    });
    vm.runInContext(script, context);
    return {
        node: key => dashboard.querySelector(key), calls, redirects, events, classes,
        answer(data = next, status = 200) { next = data; httpStatus = status; resolveRequest(); },
        fail() { failure = true; resolveRequest(); },
        recover() { failure = false; },
        frame(now) {
            const callbacks = [...frames.values()];
            frames.clear();
            callbacks.forEach(callback => callback(now));
        },
    };
}

// BAGIAN | Skenario statistik, retry, dan sesi habis
test('counts and composition advance together and refresh starts at the visible values', async () => {
    const ui = environment(counts, { motion: true });
    ui.answer();
    await settle();
    const total = ui.node('[data-count="total"]');
    const bar = ui.node('[data-segment="to_do"]');
    assert.equal(total.textContent, '—');
    ui.frame(100);
    assert.equal(bar.style.width, '0%');
    ui.frame(300);
    assert.ok(parseFloat(bar.style.width) > 0 && parseFloat(bar.style.width) < 50);
    ui.frame(680);
    assert.equal(total.textContent, '4');
    assert.equal(bar.style.width, '50%');

    const refresh = ui.node('[data-dashboard-refresh]').click();
    ui.answer({ ...counts, total: 8, done: 5 });
    await refresh;
    ui.frame(800);
    assert.equal(total.textContent, '4');
    assert.equal(bar.style.width, '50%');
    ui.frame(1380);
    assert.equal(total.textContent, '8');
    assert.equal(bar.style.width, '25%');
});

test('reduced motion displays the final statistics immediately', async () => {
    const ui = environment(counts, { motion: true, reduced: true });
    ui.answer();
    await settle();
    assert.equal(ui.node('[data-count="total"]').textContent, '4');
    assert.equal(ui.node('[data-segment="to_do"]').style.width, '50%');
});

test('recent task card links to detail and uses the saved label color', async () => {
    const ui = environment({
        ...counts,
        recent_tasks: [{ id: 2, title: 'Jadwal Kuliah', status: 'to_do', labels: [{ name: 'Kampus', color: 'purple' }] }],
    });
    ui.answer();
    await settle();
    const [row] = ui.node('[data-recent-tasks]').children;
    const [card] = row.children;
    assert.equal(card.href, '/tasks/2');
    assert.equal(card.children[1].textContent, 'Jadwal Kuliah');
    assert.equal(card.children[2].children[0].textContent, 'Kampus');
    assert.equal(card.children[2].children[0].className, 'task-label label-color-purple');
});

test('first load uses placeholders, prevents duplicate requests, and renders API counts', async () => {
    const ui = environment();
    assert.equal(ui.node('[data-count="total"]').textContent, '—');
    assert.equal(ui.node('[data-dashboard-content]').attributes['aria-busy'], 'true');
    await ui.node('[data-dashboard-refresh]').click();
    assert.equal(ui.calls.length, 1);
    ui.answer();
    await settle();
    assert.equal(ui.node('[data-count="total"]').textContent, '4');
    assert.equal(ui.node('[data-completion-rate]').textContent, '25%');
    assert.equal(ui.node('[data-segment="to_do"]').style.width, '50%');
    assert.equal(ui.node('[data-dashboard-refresh]').disabled, false);
    assert.equal(ui.node('[data-dashboard-content]').attributes['aria-busy'], 'false');
    assert.equal(ui.classes.has('has-overdue'), true);
    assert.match(ui.node('[data-dashboard-status]').textContent, /WIB/);
});

test('zero tasks show empty state without a misleading chart or NaN', async () => {
    const ui = environment({ ...counts, total: 0, to_do: 0, in_progress: 0, done: 0, overdue: 0 });
    ui.answer(); await settle();
    assert.equal(ui.node('[data-dashboard-empty]').hidden, false);
    assert.equal(ui.node('[data-composition]').hidden, true);
    assert.equal(ui.node('[data-count="total"]').textContent, '0');
    assert.equal(ui.node('[data-segment="done"]').style.width, '0%');
    assert.match(ui.node('[data-overdue-summary]').textContent, /Belum ada deadline/);
});

test('initial network failure leaves placeholders and retry recovers', async () => {
    const ui = environment();
    ui.fail(); await settle();
    assert.equal(ui.node('[data-count="total"]').textContent, '—');
    assert.equal(ui.node('[data-dashboard-error]').hidden, false);
    ui.recover();
    const retry = ui.node('[data-dashboard-refresh]').click();
    ui.answer(); await retry;
    assert.equal(ui.node('[data-count="total"]').textContent, '4');
    assert.equal(ui.node('[data-dashboard-error]').hidden, true);
});

test('refresh failure preserves last values and marks them stale', async () => {
    const ui = environment();
    ui.answer(); await settle();
    const refresh = ui.node('[data-dashboard-refresh]').click();
    ui.fail(); await refresh;
    assert.equal(ui.node('[data-count="total"]').textContent, '4');
    assert.match(ui.node('[data-dashboard-status]').textContent, /Angka terakhir/);
    assert.equal(ui.node('[data-dashboard-refresh]').disabled, false);
});

test('malformed or inconsistent data cannot partially replace current values', async () => {
    const ui = environment();
    ui.answer(); await settle();
    for (const invalid of [{ ...counts, total: 99 }, { ...counts, overdue: 4 }, { ...counts, done: -1 }, { ...counts, updated_at: 'invalid' }, null]) {
        const refresh = ui.node('[data-dashboard-refresh]').click();
        ui.answer(invalid); await refresh;
        assert.equal(ui.node('[data-count="total"]').textContent, '4');
        assert.equal(ui.node('[data-dashboard-error]').hidden, false);
    }
});

test('expired session redirects to login', async () => {
    const ui = environment();
    ui.answer(null, 401); await settle();
    assert.deepEqual(ui.redirects, ['/login']);
});

test('history restoration reloads counts and successful refresh replaces data', async () => {
    const ui = environment();
    ui.answer(); await settle();
    ui.events.pageshow({ persisted: false });
    assert.equal(ui.calls.length, 1);
    ui.events.pageshow({ persisted: true });
    assert.equal(ui.calls.length, 2);
    ui.answer({ ...counts, total: 3, to_do: 1, overdue: 0 }); await settle();
    assert.equal(ui.node('[data-count="total"]').textContent, '3');
    assert.equal(ui.classes.has('has-overdue'), false);
    assert.match(ui.node('[data-overdue-summary]').textContent, /Tidak ada tugas/);
});
