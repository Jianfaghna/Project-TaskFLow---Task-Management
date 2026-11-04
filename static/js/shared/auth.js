// FILE | Interaksi registrasi, login, logout, dan request API

"use strict";

// BAGIAN | Pesan umum dan validasi per field
function showMessage(message) {
    const container = document.querySelector("[data-form-message]");
    if (container) {
        container.textContent = message;
        container.hidden = !message;
    }
}

function clearFieldErrors(form) {
    for (const field of form.querySelectorAll(".is-invalid")) {
        field.classList.remove("is-invalid");
        field.removeAttribute("aria-invalid");
    }
    for (const error of form.querySelectorAll(".invalid-feedback")) {
        error.textContent = "";
    }
}

function showFieldErrors(form, errors) {
    let firstInvalid = null;
    for (const [name, message] of Object.entries(errors || {})) {
        const field = form.elements.namedItem(name);
        const feedback = document.getElementById(`${name}-error`);
        if (field && feedback) {
            field.classList.add("is-invalid");
            field.setAttribute("aria-invalid", "true");
            feedback.textContent = message;
            firstInvalid ||= field;
        }
    }
    firstInvalid?.focus();
}

// BAGIAN | Request JSON dan token CSRF
async function requestJSON(endpoint, method = "GET", payload) {
    const options = {
        method,
        credentials: "same-origin",
        headers: { "Accept": "application/json" },
    };
    if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
        options.headers["X-CSRFToken"] = document.querySelector('meta[name="csrf-token"]').content;
    }
    if (payload !== undefined) {
        if (payload instanceof FormData) {
            options.body = payload;
        } else {
            options.headers["Content-Type"] = "application/json";
            options.body = JSON.stringify(payload);
        }
    }
    const response = await fetch(endpoint, options);
    let result = null;
    if (response.status !== 204) {
        try {
            result = await response.json();
        } catch (error) {
            if (!(error instanceof SyntaxError)) throw error;
        }
    }
    return { response, result };
}

// BAGIAN | Pengiriman form Login atau Register
const authForm = document.querySelector("[data-auth-form]");
if (authForm) {
    // BAGIAN | Tampilkan kolom Login yang perlu diisi dalam satu kali submit
    const loginFields = authForm.hasAttribute("data-login-form") ? authForm.elements : null;
    if (loginFields) {
        authForm.noValidate = true;
        for (const name of ["email", "password"]) {
            const field = loginFields.namedItem(name);
            field.addEventListener("input", () => {
                if (!field.validity.valid || !field.classList.contains("is-invalid")) return;
                field.classList.remove("is-invalid");
                field.removeAttribute("aria-invalid");
                document.getElementById(`${name}-error`).textContent = "";
            });
        }
    }

    authForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const submit = authForm.querySelector('[type="submit"]');
        if (submit.disabled) return;
        clearFieldErrors(authForm);
        showMessage("");
        const payload = Object.fromEntries(new FormData(authForm));
        delete payload.csrf_token;
        if (loginFields) {
            const errors = {};
            if (!payload.email.trim()) errors.email = "Email wajib diisi.";
            else if (loginFields.namedItem("email").validity.typeMismatch) errors.email = "Masukkan alamat email yang valid.";
            if (!payload.password) errors.password = "Password wajib diisi.";
            if (Object.keys(errors).length) {
                showFieldErrors(authForm, errors);
                return;
            }
        }
        const label = submit.textContent;
        submit.disabled = true;
        submit.textContent = "Memproses...";
        authForm.setAttribute("aria-busy", "true");
        try {
            const { response, result } = await requestJSON(authForm.action, "POST", payload);
            if (!response.ok || !result?.success) {
                showMessage(result?.error?.message || "Permintaan gagal diproses. Silakan coba lagi.");
                showFieldErrors(authForm, result?.error?.fields);
                if (loginFields && result?.error?.code === "INVALID_CREDENTIALS") {
                    document.querySelector("[data-form-message]")?.focus();
                }
                return;
            }
            window.location.assign(result.data.redirect_url);
        } catch {
            showMessage("Tidak dapat menghubungi server. Periksa koneksi dan coba lagi.");
        } finally {
            submit.disabled = false;
            submit.textContent = label;
            authForm.removeAttribute("aria-busy");
        }
    });
}

// BAGIAN | Konfirmasi, request, dan error Logout
const logoutButton = document.querySelector("[data-logout]");
if (logoutButton) {
    const logoutError = document.querySelector("[data-logout-error]");
    function showLogoutError(message) {
        logoutError.textContent = message;
        logoutError.hidden = !message;
    }

    logoutButton.addEventListener("click", async () => {
        if (logoutButton.disabled) return;
        try {
            const confirmed = window.TaskFlowUI
                ? await window.TaskFlowUI.confirmLogout()
                : window.confirm("Keluar dari TaskFlow?");
            if (!confirmed || logoutButton.disabled) return;
        } catch {
            showLogoutError("Konfirmasi keluar gagal dibuka. Muat ulang halaman dan coba lagi.");
            return;
        }
        logoutButton.disabled = true;
        logoutButton.setAttribute("aria-busy", "true");
        showLogoutError("");
        try {
            const { response, result } = await requestJSON(logoutButton.dataset.endpoint, "POST", {});
            if (response.status === 401) {
                window.location.assign("/login");
                return;
            }
            if (!response.ok || !result?.success) {
                showLogoutError(result?.error?.message || "Logout gagal. Silakan coba lagi.");
                return;
            }
            window.location.assign(result.data.redirect_url);
        } catch {
            showLogoutError("Logout belum dapat dikonfirmasi. Periksa koneksi dan coba lagi.");
        } finally {
            logoutButton.disabled = false;
            logoutButton.removeAttribute("aria-busy");
            logoutButton.focus();
        }
    });
}
