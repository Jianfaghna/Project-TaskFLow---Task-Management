// FILE | Memuat dan memperbarui checklist dari Detail Tugas
"use strict";

(() => {
    const panel = document.querySelector("[data-checklist]");
    if (!panel) return;
    const endpoint = panel.dataset.endpoint;
    const list = panel.querySelector("[data-checklist-items]");
    const fieldset = panel.querySelector("fieldset");
    const error = panel.querySelector("[data-checklist-error]");
    const retry = panel.querySelector("[data-checklist-retry]");
    const progress = panel.querySelector("progress");
    const summary = panel.querySelector("[data-checklist-progress]");
    const empty = panel.querySelector("[data-checklist-empty]");
    const template = panel.querySelector("template");
    let items = [];
    let loaded = false;
    let pending = false;

    // BAGIAN | Request, sesi habis, dan pemulihan setelah gagal
    async function run(url, method, payload, onSuccess) {
        if (pending) return false;
        pending = true;
        fieldset.disabled = true;
        retry.disabled = true;
        panel.setAttribute("aria-busy", "true");
        error.hidden = true;
        try {
            const { response, result } = await requestJSON(url, method, payload);
            if (response.status === 401) {
                window.location.assign("/login");
                return false;
            }
            if (response.status !== 204 && (!response.ok || !result?.success)) {
                throw new Error(result?.error?.message || "Checklist gagal diproses. Coba lagi.");
            }
            onSuccess(result?.data);
            return true;
        } catch (failure) {
            error.textContent = failure instanceof TypeError
                ? "Koneksi terputus. Muat ulang halaman untuk memeriksa hasil sebelum mencoba lagi."
                : failure.message;
            error.hidden = false;
            return false;
        } finally {
            pending = false;
            fieldset.disabled = !loaded;
            retry.disabled = false;
            panel.removeAttribute("aria-busy");
        }
    }

    // BAGIAN | Baris checklist dan progres dari data server
    function updateProgress() {
        const done = items.filter(item => item.completed).length;
        summary.textContent = `${done} dari ${items.length} selesai`;
        progress.max = items.length || 1;
        progress.value = done;
        progress.hidden = !items.length;
        empty.hidden = Boolean(items.length);
    }

    function appendItem(item) {
        const row = template.content.firstElementChild.cloneNode(true);
        const checkbox = row.querySelector("input");
        const url = `${endpoint}/${item.id}`;
        row.querySelector("label span").textContent = item.text;
        checkbox.checked = item.completed;
        checkbox.addEventListener("change", async () => {
            const succeeded = await run(url, "PATCH", { completed: checkbox.checked }, data => {
                item.completed = data.item.completed;
                updateProgress();
            });
            if (!succeeded) checkbox.checked = item.completed;
            checkbox.focus();
        });
        list.append(row);
    }

    async function load() {
        retry.hidden = true;
        summary.textContent = "Memuat checklist…";
        const succeeded = await run(endpoint, "GET", undefined, data => {
            items = data.items;
            list.replaceChildren();
            items.forEach(appendItem);
            loaded = true;
            updateProgress();
        });
        if (!succeeded) {
            summary.textContent = "Checklist belum tersedia";
            retry.hidden = false;
        }
    }

    // BAGIAN | Muat ulang jika pemuatan gagal
    retry.addEventListener("click", load);
    load();
})();
