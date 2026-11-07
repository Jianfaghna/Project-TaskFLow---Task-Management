// FILE | Interaksi form tugas dan penghapusan

"use strict";

// BAGIAN | Validasi, tambah, dan edit tugas
const taskForm = document.querySelector("[data-task-form]");
if (taskForm) {
    let recoverSession = false;
    let saveOutcomeUnconfirmed = false;

    function promptLogin() {
        showMessage("Sesi berakhir. Isian masih ada di halaman ini. Masuk dengan akun yang sama di tab baru, lalu kembali dan tekan Simpan.");
        const message = document.querySelector("[data-form-message]");
        if (!message) return;
        const link = document.createElement("a");
        link.href = "/login";
        link.target = "_blank";
        link.rel = "noopener";
        link.className = "form-recovery-link";
        link.textContent = "Buka Login di tab baru";
        message.append(link);
        link.focus();
    }

    taskForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const submit = taskForm.querySelector('[type="submit"]') || document.getElementById("save-edited-task");
        if (submit.disabled) return;
        clearFieldErrors(taskForm);
        showMessage("");
        const formData = new FormData(taskForm);
        const payload = Object.fromEntries(formData);
        delete payload.csrf_token;
        const attachment = payload.attachment_file;
        delete payload.attachment_file;
        if (Object.hasOwn(payload, "labels_present")) {
            delete payload.labels_present;
            delete payload.label_name;
            delete payload.label_color;
            const colors = formData.getAll("label_color");
            payload.labels = formData.getAll("label_name").map((name, index) => ({ name, color: colors[index] }));
        }
        if (Object.hasOwn(payload, "description") && payload.description === "") payload.description = null;
        if (Object.hasOwn(payload, "due_date") && payload.due_date === "") payload.due_date = null;
        if (Object.hasOwn(payload, "owner_id")) payload.owner_id = Number(payload.owner_id);
        const label = submit.textContent;
        submit.disabled = true;
        submit.textContent = "Menyimpan...";
        taskForm.setAttribute("aria-busy", "true");
        try {
            if (Object.hasOwn(payload, "description_delta")) {
                delete payload.description;
                payload.description_delta = JSON.parse(payload.description_delta);
            }
            if (Object.hasOwn(payload, "checklist_changes")) {
                payload.checklist_changes = JSON.parse(payload.checklist_changes);
            }
            if (recoverSession) {
                const session = await requestJSON("/api/auth/me");
                if (session.response.status === 401) {
                    promptLogin();
                    return;
                }
                if (!session.response.ok || !session.result?.data?.csrf_token) {
                    showMessage("Sesi belum bisa diperiksa. Coba simpan lagi saat koneksi kembali.");
                    return;
                }
                if (String(session.result.data.user?.id) !== taskForm.dataset.userId) {
                    showMessage("Akun yang aktif berbeda. Masuk kembali dengan akun yang membuka form ini.");
                    return;
                }
                document.querySelector('meta[name="csrf-token"]').content = session.result.data.csrf_token;
                recoverSession = false;
            }
            if (saveOutcomeUnconfirmed && !window.confirm("Simpanan sebelumnya belum bisa dipastikan. Sudah periksa daftar tugas dan ingin mencoba simpan lagi?")) {
                showMessage("Periksa daftar tugas sebelum mencoba simpan lagi. Isian masih tersedia.");
                return;
            }
            let body = payload;
            if (attachment?.size > 5 * 1024 * 1024) {
                showMessage("Ukuran lampiran maksimal 5 MB. Pilih file yang lebih kecil.");
                return;
            }
            if (attachment?.name) {
                body = new FormData();
                body.append("task", JSON.stringify(payload));
                body.append("file", attachment);
            }
            const { response, result } = await requestJSON(taskForm.action, taskForm.dataset.method, body);
            if (response.status === 401) {
                recoverSession = true;
                promptLogin();
                return;
            }
            if (result?.error?.code === "CSRF_FAILED") {
                recoverSession = true;
                showMessage("Token keamanan kedaluwarsa. Isian masih tersedia. Tekan Simpan lagi untuk memeriksa sesi dan melanjutkan.");
                return;
            }
            const redirectUrl = result?.data?.redirect_url;
            const validRedirect = typeof redirectUrl === "string" && /^\/(?![\/\\])[^\s\\\u0000-\u001f\u007f]+$/.test(redirectUrl);
            if (!response.ok || result?.success !== true || !validRedirect) {
                saveOutcomeUnconfirmed = response.status >= 500 || response.ok;
                let message = result?.error?.message || "Tugas gagal disimpan. Periksa isian dan coba lagi.";
                if (saveOutcomeUnconfirmed) {
                    message = "Hasil simpan belum bisa dipastikan. Isian masih tersedia. Periksa daftar tugas sebelum mencoba lagi.";
                } else if (response.status === 400) {
                    message = "Isian tugas tidak bisa diproses. Periksa kembali form dan coba lagi.";
                } else if (response.status === 413 && attachment?.name) {
                    message = "Ukuran lampiran maksimal 5 MB. Pilih file yang lebih kecil.";
                } else if (response.status === 413) {
                    message = "Isian terlalu besar untuk disimpan sekaligus. Kurangi jumlah perubahan, lalu coba lagi.";
                }
                showMessage(message);
                showFieldErrors(taskForm, result?.error?.fields);
                if (result?.error?.fields?.description) {
                    const editor = taskForm.querySelector("[data-description-input] .ql-editor");
                    editor?.setAttribute("aria-invalid", "true");
                    if (document.activeElement === document.body) editor?.focus();
                }
                return;
            }
            window.location.assign(redirectUrl);
        } catch {
            if (!recoverSession) saveOutcomeUnconfirmed = true;
            showMessage("Tidak dapat menghubungi server. Data belum dapat dikonfirmasi tersimpan; periksa daftar tugas sebelum mencoba lagi.");
        } finally {
            submit.disabled = false;
            submit.textContent = label;
            taskForm.removeAttribute("aria-busy");
        }
    });
}

// BAGIAN | Konfirmasi dan penghapusan tugas
function bindTaskDeleteButtons(root) {
    for (const button of root.querySelectorAll("[data-task-delete]")) {
        button.addEventListener("click", async () => {
            if (button.disabled) return;
            const confirmed = window.TaskFlowUI
                ? await window.TaskFlowUI.confirmDelete(button.dataset.title)
                : window.confirm(`Hapus tugas “${button.dataset.title}”? Tindakan ini tidak dapat dibatalkan.`);
            if (!confirmed) return;
            showMessage("");
            button.disabled = true;
            try {
                const { response, result } = await requestJSON(button.dataset.endpoint, "DELETE");
                if (response.status === 401) {
                    window.location.assign("/login");
                    return;
                }
                if (response.status !== 204) {
                    showMessage(result?.error?.message || "Tugas gagal dihapus.");
                    return;
                }
                window.location.assign(button.dataset.returnUrl);
            } catch {
                showMessage("Tidak dapat menghubungi server. Muat ulang daftar tugas untuk memeriksa hasil penghapusan.");
            } finally {
                button.disabled = false;
            }
        });
    }
}
bindTaskDeleteButtons(document);
