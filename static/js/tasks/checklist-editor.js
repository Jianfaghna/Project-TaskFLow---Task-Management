// FILE | Menyiapkan langkah checklist di form Tambah dan Edit Tugas
"use strict";

(() => {
    const editor = document.querySelector("[data-checklist-editor]");
    if (!editor) return;
    const form = editor.closest("form");
    const steps = editor.querySelector("[data-editor-steps]");
    const template = editor.querySelector("template");
    const error = editor.querySelector("[data-editor-error]");
    const retry = form.querySelector("[data-editor-retry]");
    const changesByRow = new Map();
    const deleted = [];

    // BAGIAN | Draf baris checklist dan perubahan yang dikirim bersama tugas
    function appendStep(item) {
        const row = template.content.firstElementChild.cloneNode(true);
        const input = row.querySelector("input");
        input.value = item?.text ?? "";
        changesByRow.set(row, { input, item });
        row.querySelector("button").addEventListener("click", () => {
            if (item) deleted.push({ id: item.id, delete: true });
            changesByRow.delete(row);
            row.remove();
            editor.querySelector("[data-editor-add]").focus();
        });
        steps.append(row);
        return input;
    }

    editor.querySelector("[data-editor-add]").addEventListener("click", () => appendStep().focus());
    form.addEventListener("formdata", event => {
        const changes = [...deleted];
        for (const { input, item } of changesByRow.values()) {
            const text = input.value.trim();
            if (!item) changes.push({ text });
            else if (text !== item.text) changes.push({ id: item.id, text });
        }
        if (changes.length) event.formData.set("checklist_changes", JSON.stringify(changes));
    });

    // BAGIAN | Memuat langkah yang sudah ada saat membuka Edit Tugas
    async function load() {
        retry.hidden = true;
        error.hidden = true;
        editor.setAttribute("aria-busy", "true");
        try {
            const { response, result } = await requestJSON(editor.dataset.endpoint);
            if (response.status === 401) {
                window.location.assign("/login");
                return;
            }
            if (!response.ok || !Array.isArray(result?.data?.items)) {
                throw new Error("Checklist belum bisa dimuat.");
            }
            result.data.items.forEach(appendStep);
            editor.disabled = false;
        } catch {
            error.textContent = "Checklist belum bisa dimuat. Coba lagi untuk mengedit langkah.";
            error.hidden = false;
            retry.hidden = false;
        } finally {
            editor.removeAttribute("aria-busy");
        }
    }
    if (editor.dataset.endpoint) {
        retry.addEventListener("click", load);
        load();
    }
})();
