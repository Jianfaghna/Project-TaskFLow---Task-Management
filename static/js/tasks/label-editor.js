// FILE | Tambah, hapus, dan pilih warna label pada form tugas
"use strict";

(() => {
    const editor = document.querySelector("[data-label-editor]");
    if (!editor) return;
    const rows = editor.querySelector("[data-label-rows]");
    const add = editor.querySelector("[data-label-add]");
    const template = editor.querySelector("template");

    // BAGIAN | Pratinjau warna dan pengelolaan baris
    function updateLimit() {
        add.disabled = rows.children.length >= 12;
    }
    add.addEventListener("click", () => {
        const row = template.content.firstElementChild.cloneNode(true);
        rows.append(row);
        updateLimit();
        row.querySelector("input").focus();
    });
    rows.addEventListener("click", event => {
        const button = event.target.closest("[data-label-color], [data-label-remove]");
        if (!button) return;
        const row = button.closest(".label-editor-row");
        if (button.hasAttribute("data-label-color")) {
            row.querySelector('input[name="label_color"]').value = button.dataset.labelColor;
            for (const swatch of row.querySelectorAll("[data-label-color]")) {
                swatch.setAttribute("aria-pressed", String(swatch === button));
            }
            return;
        }
        row.remove();
        updateLimit();
        add.focus();
    });
    updateLimit();
})();
