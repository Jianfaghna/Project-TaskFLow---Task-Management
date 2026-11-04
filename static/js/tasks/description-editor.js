// FILE | Toolbar deskripsi, tautan, dan sinkronisasi dengan form tugas

"use strict";

(() => {
    const wrapper = document.querySelector("[data-description-editor]");
    if (!wrapper) return;
    const source = document.getElementById("description");
    const form = source.form;
    const deltaField = form.elements.namedItem("description_delta");
    function useTextFallback() {
        const notice = document.getElementById("description-fallback");
        source.readOnly = !deltaField.disabled;
        notice.textContent = source.readOnly
            ? "Editor format gagal dimuat. Deskripsi berformat tetap tersimpan. Muat ulang halaman untuk mengedit deskripsi."
            : "Editor format gagal dimuat. Deskripsi dapat diisi sebagai teks biasa.";
        notice.hidden = false;
    }
    if (!window.Quill) {
        useTextFallback();
        return;
    }

    const toolbar = wrapper.querySelector("[data-description-toolbar]");
    const count = document.querySelector("[data-description-count]");
    const feedback = document.getElementById("description-error");
    const linkDialog = document.querySelector("[data-description-link-dialog]");
    const linkInput = document.getElementById("description-link");
    const limit = source.maxLength;
    let linkRange;

    // BAGIAN | Editor dan pilihan format yang diizinkan
    let quill;
    try {
        quill = new window.Quill(wrapper.querySelector("[data-description-input]"), {
            placeholder: source.placeholder,
            formats: ["header", "bold", "italic", "list", "link"],
            modules: {
                toolbar: {
                    container: toolbar,
                    handlers: {
                        link(value) {
                            if (!value) {
                                this.quill.format("link", false, "user");
                                return;
                            }
                            linkRange = this.quill.getSelection();
                            if (!linkRange) return;
                            linkInput.value = "";
                            linkInput.setCustomValidity("");
                            linkDialog.returnValue = "cancel";
                            linkDialog.showModal();
                        },
                    },
                },
            },
        });
        if (deltaField.disabled) quill.setContents([{ insert: source.value + "\n" }], "silent");
        else quill.setContents(JSON.parse(deltaField.value), "silent");
    } catch {
        useTextFallback();
        return;
    }

    const editable = quill.root;
    editable.setAttribute("role", "textbox");
    editable.setAttribute("aria-multiline", "true");
    editable.setAttribute("aria-labelledby", "description-label");
    editable.setAttribute("aria-describedby", "description-hint description-error");
    editable.tabIndex = 0;
    document.getElementById("description-label").addEventListener("click", (event) => {
        event.preventDefault();
        quill.focus();
    });
    source.hidden = true;
    source.removeAttribute("maxlength");
    wrapper.hidden = false;
    count.hidden = false;

    // BAGIAN | Lindungi isi yang sedang dikirim agar tidak ada edit yang tertinggal
    new MutationObserver(() => {
        const saving = form.getAttribute("aria-busy") === "true";
        quill.enable(!saving);
        for (const control of toolbar.querySelectorAll("button, select")) control.disabled = saving;
    }).observe(form, { attributes: true, attributeFilter: ["aria-busy"] });

    // BAGIAN | Tempel teks dan hitung batas teks tanpa markup
    const Delta = window.Quill.import("delta");
    editable.addEventListener("paste", (event) => {
        if (!event.clipboardData) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        const text = event.clipboardData.getData("text/plain").replace(/\r\n?/g, "\n");
        const range = quill.getSelection(true);
        if (!text || !range) return;
        const selectedText = quill.getText(range.index, range.length);
        const available = limit - [...source.value].length + [...selectedText].length;
        if (text.length > available * 2 || [...text].length > available) {
            feedback.textContent = "Teks terlalu panjang untuk ditempel. Sisakan maksimal 1.000 karakter.";
            return;
        }
        quill.updateContents(new Delta().retain(range.index).delete(range.length).insert(text), "user");
        quill.setSelection(range.index + text.length, 0, "silent");
    }, true);
    editable.addEventListener("drop", (event) => {
        event.preventDefault();
        event.stopImmediatePropagation();
        feedback.textContent = "Tempel teks ke deskripsi atau tambahkan file lewat Lampiran.";
    }, true);

    function updateCount() {
        const length = [...source.value].length;
        count.textContent = length + " / " + limit;
        count.classList.toggle("description-over-limit", length > limit);
        return length <= limit;
    }
    updateCount();
    quill.on("text-change", () => {
        const operations = quill.getContents().ops;
        source.value = quill.getText().slice(0, -1);
        deltaField.disabled = !operations.some((operation) => operation.attributes);
        deltaField.value = deltaField.disabled ? "" : JSON.stringify(operations);
        source.classList.remove("is-invalid");
        source.removeAttribute("aria-invalid");
        editable.removeAttribute("aria-invalid");
        feedback.textContent = "";
        updateCount();
    });
    form.addEventListener("submit", (event) => {
        if (updateCount()) {
            editable.removeAttribute("aria-invalid");
            return;
        }
        event.preventDefault();
        event.stopImmediatePropagation();
        source.classList.add("is-invalid");
        editable.setAttribute("aria-invalid", "true");
        feedback.textContent = "Deskripsi maksimal 1.000 karakter.";
        quill.focus();
    }, true);

    // BAGIAN | Tautan HTTP/HTTPS yang aman untuk dirender
    linkInput.addEventListener("input", () => linkInput.setCustomValidity(""));
    linkInput.form.addEventListener("submit", (event) => {
        if (event.submitter?.value === "cancel") return;
        const value = linkInput.value;
        try {
            const url = new URL(value);
            if (!/^https?:\/\//i.test(value) || /[\s\\\u0000-\u001f\u007f]/.test(value)
                || !url.hostname || url.username || url.password || url.port === "0") throw new Error();
        } catch {
            event.preventDefault();
            linkInput.setCustomValidity("Masukkan alamat web HTTP atau HTTPS yang valid.");
            linkInput.reportValidity();
        }
    });
    linkDialog.addEventListener("close", () => {
        if (!linkRange) return;
        const { index, length } = linkRange;
        linkRange = null;
        if (linkDialog.returnValue !== "confirm") {
            quill.setSelection(index, length);
            return;
        }
        const url = linkInput.value;
        if (length) quill.formatText(index, length, "link", url, "user");
        else quill.insertText(index, url, "link", url, "user");
        quill.setSelection(index + (length || url.length), 0);
    });
})();
