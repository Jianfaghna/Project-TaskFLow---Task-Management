// FILE | Kontrol antarmuka yang dipakai lintas halaman

"use strict";

(() => {
    // BAGIAN | Tampilkan atau sembunyikan password
    for (const button of document.querySelectorAll("[data-password-toggle]")) {
        button.addEventListener("click", () => {
            const field = document.getElementById(button.dataset.passwordToggle);
            if (!field) return;
            const visible = field.type === "password";
            field.type = visible ? "text" : "password";
            button.setAttribute("aria-pressed", String(visible));
        });
    }

    // BAGIAN | Navigasi mobile dan fokus keyboard
    const sidebar = document.getElementById("app-sidebar");
    const toggle = document.querySelector("[data-sidebar-toggle]");
    const backdrop = document.querySelector(".sidebar-backdrop");
    const mobile = window.matchMedia("(max-width: 991px)");
    const accountMenu = document.querySelector("[data-account-menu]");
    let sidebarOpen = false;

    function setSidebar(open, returnFocus = true) {
        if (!sidebar || !toggle) return;
        sidebarOpen = mobile.matches && open;
        document.body.classList.toggle("sidebar-open", sidebarOpen);
        toggle.setAttribute("aria-expanded", String(sidebarOpen));
        sidebar.inert = mobile.matches && !sidebarOpen;
        if (backdrop) backdrop.hidden = !sidebarOpen;
        if (!sidebarOpen && accountMenu) accountMenu.open = false;
        if (sidebarOpen) sidebar.querySelector("[data-sidebar-close]")?.focus();
        else if (mobile.matches && returnFocus) toggle.focus();
    }
    toggle?.addEventListener("click", () => setSidebar(!sidebarOpen));
    for (const button of document.querySelectorAll("[data-sidebar-close]")) {
        button.addEventListener("click", () => setSidebar(false));
    }
    mobile.addEventListener("change", () => setSidebar(false, false));
    setSidebar(false, false);
    document.addEventListener("click", (event) => {
        if (accountMenu?.open && !accountMenu.contains(event.target) && !document.querySelector("dialog[open]")) {
            accountMenu.open = false;
        }
    });
    document.addEventListener("keydown", (event) => {
        if (document.querySelector("dialog[open]")) return;
        if (event.key === "Escape" && accountMenu?.open) {
            accountMenu.open = false;
            accountMenu.querySelector("summary").focus();
            return;
        }
        if (!sidebarOpen) return;
        if (event.key === "Escape") setSidebar(false);
        if (event.key === "Tab") {
            const elements = [...sidebar.querySelectorAll('a[href], button:not([disabled]), summary')]
                .filter((element) => !element.closest(".account-menu-panel") || accountMenu.open);
            const first = elements[0];
            const last = elements[elements.length - 1];
            if (event.shiftKey && document.activeElement === first) {
                event.preventDefault(); last?.focus();
            } else if (!event.shiftKey && document.activeElement === last) {
                event.preventDefault(); first?.focus();
            }
        }
    });

    // BAGIAN | Dialog konfirmasi hapus dan logout
    function confirmAction(dialog, fallback) {
        if (!dialog || typeof dialog.showModal !== "function") {
            return Promise.resolve(window.confirm(fallback));
        }
        if (dialog.open) return Promise.resolve(false);
        dialog.returnValue = "cancel";
        dialog.showModal();
        return new Promise((resolve) => {
            dialog.addEventListener("close", () => resolve(dialog.returnValue === "confirm"), { once: true });
        });
    }

    window.TaskFlowUI = {
        confirmDelete(title) {
            const dialog = document.getElementById("delete-task-dialog");
            if (dialog) dialog.querySelector("[data-delete-title]").textContent = title;
            return confirmAction(dialog, `Hapus tugas “${title}”? Tindakan ini tidak dapat dibatalkan.`);
        },
        confirmAttachmentDelete(filename) {
            const dialog = document.getElementById("delete-attachment-dialog");
            if (dialog && !dialog.open) dialog.querySelector("[data-delete-attachment-name]").textContent = filename;
            return confirmAction(dialog, `Hapus lampiran “${filename}”? Tindakan ini tidak dapat dibatalkan.`);
        },
        confirmLogout() {
            return confirmAction(document.getElementById("logout-dialog"), "Keluar dari TaskFlow?");
        },
        dismissTaskToast,
    };

    // BAGIAN | Penutupan notifikasi sukses sementara
    function dismissTaskToast(toast) {
        const action = toast.querySelector("a:not([hidden])");
        function dismissToast() {
            if (!toast.isConnected) return;
            if (action && toast.matches(":hover, :focus-within")) {
                window.setTimeout(dismissToast, 1000);
                return;
            }
            if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
                toast.remove();
                return;
            }
            toast.classList.add("is-leaving");
            toast.addEventListener("animationend", () => toast.remove(), { once: true });
            window.setTimeout(() => toast.remove(), 250);
        }
        window.setTimeout(dismissToast, action ? 8000 : 4000);
    }
    const toast = document.querySelector("[data-task-success-toast]");
    if (toast) {
        const url = new URL(window.location.href);
        url.searchParams.delete("saved");
        window.history.replaceState(window.history.state, "", url);
        dismissTaskToast(toast);
    }

    // Browsers may restore controls from the back/forward cache.
    window.addEventListener("pageshow", (event) => {
        if (event.persisted) setSidebar(false, false);
    });
})();
