// FILE | Tes JavaScript untuk aksi tugas dan logout

// Controller tests with a small DOM substitute, not a real browser session.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const authScript = fs.readFileSync(path.join(__dirname, "../static/js/shared/auth.js"), "utf8");
const tasksScript = fs.readFileSync(path.join(__dirname, "../static/js/tasks/form.js"), "utf8");

// BAGIAN | Simulasi browser, form, dan request
function environment({ confirmed = true, status = 204, result = null, formEntries = null, method = "POST", logout = false, replies = [] } = {}) {
    const calls = [];
    const redirects = [];
    const message = { textContent: "", hidden: true, append(link) { this.link = link; } };
    const csrf = { content: "csrf-token-for-test" };
    const button = {
        disabled: false, textContent: "Simpan Tugas",
        dataset: { endpoint: "/api/tasks/10", title: "Laporan", returnUrl: "/tasks?deleted=1" },
        addEventListener(name, callback) { this[name] = callback; },
        setAttribute() {}, removeAttribute() {}, focus() {},
    };
    if (logout) button.dataset.endpoint = "/api/auth/logout";
    const form = formEntries && {
        action: "/api/tasks", dataset: { method, userId: "1" },
        addEventListener(name, callback) { this[name] = callback; },
        querySelector() { return button; }, querySelectorAll() { return []; },
        setAttribute() {}, removeAttribute() {},
        elements: { namedItem() { return null; } },
    };
    const context = vm.createContext({
        document: {
            querySelector(selector) {
                if (selector === "[data-task-form]") return form;
                if (selector === "[data-form-message]") return message;
                if (selector === "[data-logout]") return logout ? button : null;
                if (selector === "[data-logout-error]") return message;
                if (selector === 'meta[name="csrf-token"]') return csrf;
                return null;
            },
            querySelectorAll() { return form || logout ? [] : [button]; },
            getElementById() { return null; },
            createElement() { return { focus() {} }; },
        },
        FormData: class {
            constructor(formElement) { this.entries = formElement ? [...formEntries] : []; }
            *[Symbol.iterator]() { yield* this.entries; }
            append(name, value) { this.entries.push([name, value]); }
            getAll(name) {
                return this.entries.filter(([key]) => key === name).map(([, value]) => value);
            }
        },
        window: {
            confirm() { return confirmed; },
            location: { assign(url) { redirects.push(url); } },
        },
        fetch: async (url, options) => {
            calls.push({ url, options });
            const reply = replies.shift() ?? { status, result };
            return {
                status: reply.status, ok: reply.status >= 200 && reply.status < 300,
                json: async () => {
                    assert.notEqual(reply.status, 204, "HTTP 204 must not be parsed as JSON");
                    return reply.result;
                },
            };
        },
    });
    vm.runInContext(authScript, context);
    vm.runInContext(tasksScript, context);
    return { context, button, form, calls, redirects, message };
}

// BAGIAN | Skenario logout, hapus, dan simpan tugas
test("task creation sends the draft and selected attachment together as multipart", async () => {
    const file = { name: "bukti.pdf", size: 1500 };
    const state = environment({
        formEntries: [["title", "Tugas dengan bukti"], ["attachment_file", file]],
        status: 201, result: { success: true, data: { redirect_url: "/tasks/10" } },
    });
    await state.form.submit({ preventDefault() {} });
    const options = state.calls[0].options;
    assert.equal(options.headers["Content-Type"], undefined);
    assert.deepEqual(JSON.parse(options.body.getAll("task")[0]), { title: "Tugas dengan bukti" });
    assert.equal(options.body.getAll("file")[0], file);
});

test("expired save preserves the form and checks the same account before retry", async () => {
    const state = environment({
        formEntries: [["title", "Draf tugas"]],
        replies: [
            { status: 401 },
            { status: 200, result: { data: { user: { id: 2 }, csrf_token: "other-token" } } },
            { status: 200, result: { data: { user: { id: 1 }, csrf_token: "fresh-token" } } },
            { status: 201, result: { success: true, data: { redirect_url: "/tasks/10" } } },
        ],
    });
    const submit = () => state.form.submit({ preventDefault() {} });
    await submit();
    assert.deepEqual(state.redirects, []);
    assert.equal(state.message.link.target, "_blank");
    await submit();
    assert.match(state.message.textContent, /Akun yang aktif berbeda/);
    assert.equal(state.calls.length, 2);
    await submit();
    assert.equal(state.calls[3].options.headers["X-CSRFToken"], "fresh-token");
    assert.equal(JSON.parse(state.calls[3].options.body).title, "Draf tugas");
    assert.deepEqual(state.redirects, ["/tasks/10"]);
});

test("cancelling logout keeps the session and does not send a request", async () => {
    const state = environment({ logout: true, confirmed: false });
    await state.button.click();
    assert.equal(state.calls.length, 0);
    assert.deepEqual(state.redirects, []);
});

test("quick status update sends only status and preserves other fields", async () => {
    const state = environment({
        method: "PATCH",
        formEntries: [["status", "done"]],
        status: 200,
        result: { success: true, data: { redirect_url: "/tasks/10?saved=updated" } },
    });
    await state.form.submit({ preventDefault() {} });
    assert.equal(state.calls[0].options.method, "PATCH");
    assert.deepEqual(JSON.parse(state.calls[0].options.body), { status: "done" });
    assert.deepEqual(state.redirects, ["/tasks/10?saved=updated"]);
});

test("task form sends checklist changes as structured JSON", async () => {
    const changes = [{ id: 2, text: "Revisi langkah" }, { id: 3, delete: true }, { text: "Langkah baru" }];
    const state = environment({
        method: "PATCH",
        formEntries: [["title", "Tugas contoh"], ["checklist_changes", JSON.stringify(changes)]],
        status: 200,
        result: { success: true, data: { redirect_url: "/tasks/10?saved=updated" } },
    });
    await state.form.submit({ preventDefault() {} });
    assert.deepEqual(JSON.parse(state.calls[0].options.body).checklist_changes, changes);
});

test("task editor preserves multiple label selections and can clear them", async () => {
    for (const labels of [[{ name: "Kampus", color: "teal" }, { name: "QA", color: "red" }], []]) {
        const state = environment({
            method: "PATCH",
            formEntries: [["labels_present", "1"], ...labels.flatMap(label => [
                ["label_name", label.name], ["label_color", label.color],
            ])],
            status: 200,
            result: { success: true, data: { redirect_url: "/tasks/10?saved=updated" } },
        });
        await state.form.submit({ preventDefault() {} });
        assert.deepEqual(JSON.parse(state.calls[0].options.body), { labels });
    }
});

test("confirmed logout sends POST and navigates to login on success", async () => {
    const state = environment({ logout: true, status: 200, result: { success: true, data: { redirect_url: "/login" } } });
    await state.button.click();
    assert.equal(state.calls[0].url, "/api/auth/logout");
    assert.equal(state.calls[0].options.method, "POST");
    assert.deepEqual(state.redirects, ["/login"]);
});

test("logout failure stays on the page and makes the button available again", async () => {
    const state = environment({ logout: true, status: 500, result: null });
    await state.button.click();
    assert.deepEqual(state.redirects, []);
    assert.match(state.message.textContent, /Logout gagal/);
    assert.equal(state.button.disabled, false);
});

test("cancelling deletion sends no request and does not navigate", async () => {
    const state = environment({ confirmed: false });
    await state.button.click();
    assert.equal(state.calls.length, 0);
    assert.deepEqual(state.redirects, []);
    assert.equal(state.button.disabled, false);
});

test("confirmed deletion sends CSRF-protected DELETE and accepts an empty 204", async () => {
    const state = environment();
    await state.button.click();
    assert.equal(state.calls.length, 1);
    assert.equal(state.calls[0].options.method, "DELETE");
    assert.equal(state.calls[0].options.headers["X-CSRFToken"], "csrf-token-for-test");
    assert.equal(state.calls[0].options.credentials, "same-origin");
    assert.equal(state.calls[0].options.body, undefined);
    assert.deepEqual(state.redirects, ["/tasks?deleted=1"]);
});

test("failed deletion displays the API error without navigating", async () => {
    const state = environment({ status: 403, result: { success: false, error: { message: "Token kedaluwarsa" } } });
    await state.button.click();
    assert.equal(state.message.textContent, "Token kedaluwarsa");
    assert.equal(state.message.hidden, false);
    assert.equal(state.button.disabled, false);
    assert.deepEqual(state.redirects, []);
});

test("a lost session redirects to login", async () => {
    const state = environment({ status: 401, result: { success: false, error: { message: "Login diperlukan" } } });
    await state.button.click();
    assert.deepEqual(state.redirects, ["/login"]);
});

test("member form omits CSRF from JSON and clears optional fields using null", async () => {
    const state = environment({
        status: 201, result: { success: true, data: { redirect_url: "/tasks/20" } },
        formEntries: [["title", "Tugas baru"], ["description", ""], ["due_date", ""],
                      ["status", "to_do"], ["priority", "medium"], ["csrf_token", "hidden-token"]],
    });
    await state.form.submit({ preventDefault() {} });
    const payload = JSON.parse(state.calls[0].options.body);
    assert.equal(state.calls[0].options.method, "POST");
    assert.equal(payload.description, null);
    assert.equal(payload.due_date, null);
    assert.equal(Object.hasOwn(payload, "csrf_token"), false);
    assert.equal(Object.hasOwn(payload, "owner_id"), false);
    assert.deepEqual(state.redirects, ["/tasks/20"]);
    assert.equal(state.button.disabled, false);
});

test("admin edit form sends PATCH and a numeric owner ID", async () => {
    const state = environment({
        method: "PATCH", status: 200, result: { success: true, data: { redirect_url: "/tasks/10" } },
        formEntries: [["title", "Tugas edit"], ["description", "Catatan"], ["due_date", "2026-11-01"],
                      ["status", "done"], ["priority", "high"], ["owner_id", "2"]],
    });
    await state.form.submit({ preventDefault() {} });
    const payload = JSON.parse(state.calls[0].options.body);
    assert.equal(state.calls[0].options.method, "PATCH");
    assert.equal(payload.owner_id, 2);
    assert.equal(payload.due_date, "2026-11-01");
    assert.equal(payload.description, "Catatan");
});

test("validation failure keeps the user on the form and re-enables submit", async () => {
    const state = environment({
        status: 422, result: { success: false, error: { message: "Periksa data", fields: { title: "Judul tidak valid" } } },
        formEntries: [["title", "ab"], ["description", ""], ["due_date", ""]],
    });
    await state.form.submit({ preventDefault() {} });
    assert.equal(state.message.textContent, "Periksa data");
    assert.equal(state.button.disabled, false);
    assert.equal(state.button.textContent, "Simpan Tugas");
    assert.deepEqual(state.redirects, []);
});

test("incomplete success response keeps the formatted draft on the form", async () => {
    const delta = [{ insert: "Catatan", attributes: { bold: true } }, { insert: "\n" }];
    const state = environment({
        status: 201, result: { success: true, data: {} },
        formEntries: [["title", "Tugas baru"], ["description", "Catatan"], ["description_delta", JSON.stringify(delta)]],
    });
    await state.form.submit({ preventDefault() {} });
    const payload = JSON.parse(state.calls[0].options.body);
    assert.deepEqual(payload.description_delta, delta);
    assert.equal(Object.hasOwn(payload, "description"), false);
    assert.match(state.message.textContent, /Hasil simpan belum bisa dipastikan/);
    assert.equal(state.button.disabled, false);
    assert.deepEqual(state.redirects, []);
});
