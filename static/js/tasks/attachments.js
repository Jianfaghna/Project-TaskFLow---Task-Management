// FILE | Daftar, unggah, dan hapus lampiran tugas
"use strict";

(() => {
    const panel = document.querySelector("[data-attachments]");
    if (!panel) return;
    const endpoint = panel.dataset.endpoint;
    const form = panel.querySelector("[data-attachment-upload]");
    const input = form.elements.namedItem("file");
    const fieldset = form.querySelector("fieldset");
    const list = panel.querySelector("[data-attachment-list]");
    const template = panel.querySelector("template");
    const status = panel.querySelector("[data-attachment-status]");
    const error = panel.querySelector("[data-attachment-error]");
    const refresh = panel.querySelector("[data-attachment-refresh]");
    const sizes = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 1 });
    let pending = false;
    let loaded = false;

    // BAGIAN | Respons dan pemulihan jika hasil permintaan belum pasti
    async function run(url, method, payload, done) {
        if (pending) return;
        pending = true;
        fieldset.disabled = true;
        refresh.disabled = true;
        panel.setAttribute("aria-busy", "true");
        error.hidden = true;
        const previousStatus = status.textContent;
        let succeeded = false;
        if (method === "GET") status.textContent = "Memuat lampiran…";
        if (method === "POST") status.textContent = "Mengunggah lampiran…";
        try {
            const { response, result } = await requestJSON(url, method, payload);
            if (response.status === 401) {
                error.textContent = "Sesi berakhir. Masuk kembali sebelum mengelola lampiran.";
                const login = document.createElement("a");
                login.href = "/login";
                login.textContent = " Buka Login";
                error.append(login);
                error.hidden = false;
                return;
            }
            if (!response.ok || (response.status !== 204 && !result?.success)) {
                error.textContent = result?.error?.message || "Lampiran gagal diproses. Coba lagi.";
                error.hidden = false;
                if (!loaded || response.status >= 500) refresh.hidden = false;
                if (response.status >= 500) loaded = false;
                return;
            }
            done(result?.data);
            succeeded = true;
        } catch {
            loaded = false;
            error.textContent = "Koneksi terputus atau respons tidak terbaca. Muat ulang daftar lampiran untuk memeriksa hasilnya.";
            error.hidden = false;
            refresh.hidden = false;
        } finally {
            pending = false;
            if (!succeeded) status.textContent = method === "GET" ? "Lampiran belum tersedia." : previousStatus;
            fieldset.disabled = !loaded;
            refresh.disabled = false;
            panel.removeAttribute("aria-busy");
        }
    }

    function appendItem(item, prepend = false) {
        const row = template.content.firstElementChild.cloneNode(true);
        row.querySelector("[data-attachment-name]").textContent = item.filename;
        const ext = item.filename.split(".").pop().toUpperCase();
        const size = item.size_bytes >= 1024 * 1024
            ? `${sizes.format(item.size_bytes / (1024 * 1024))} MB`
            : `${sizes.format(item.size_bytes / 1024)} KB`;
        row.querySelector("[data-attachment-size]").textContent = `${ext} · ${size}`;
        row.querySelector("[data-attachment-download]").href = item.download_url;
        const remove = row.querySelector("[data-attachment-delete]");
        remove.setAttribute("aria-label", `Hapus lampiran ${item.filename}`);
        remove.addEventListener("click", () => {
            if (pending || !loaded || !window.confirm("Hapus lampiran ini?")) return;
            run(item.delete_url, "DELETE", undefined, () => {
                row.remove();
                status.textContent = list.children.length ? "Lampiran dihapus." : "Lampiran dihapus. Belum ada lampiran.";
            });
        });
        if (prepend) list.prepend(row);
        else list.append(row);
    }

    function load() {
        run(endpoint, "GET", undefined, data => {
            list.replaceChildren();
            data.items.forEach(item => appendItem(item));
            loaded = true;
            refresh.hidden = true;
            status.textContent = data.items.length ? `${data.items.length} lampiran` : "Belum ada lampiran.";
        });
    }

    form.addEventListener("submit", event => {
        event.preventDefault();
        if (!loaded || pending) return;
        if (input.files[0]?.size > 5 * 1024 * 1024) {
            error.textContent = "Ukuran lampiran maksimal 5 MB.";
            error.hidden = false;
            input.focus();
            return;
        }
        run(endpoint, "POST", new FormData(form), data => {
            appendItem(data.item, true);
            form.reset();
            status.textContent = "Lampiran berhasil diunggah.";
        });
    });
    refresh.addEventListener("click", load);
    load();
})();
