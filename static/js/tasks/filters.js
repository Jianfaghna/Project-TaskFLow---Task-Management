// FILE | Ganti tampilan Board atau Daftar dan perbarui filter tanpa memuat ulang halaman

"use strict";

(() => {
    const region = document.querySelector("[data-task-list-region]");
    const status = document.querySelector("[data-task-filter-status]");
    const error = document.querySelector("[data-task-filter-error]");
    const pagePath = window.location.pathname;
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let request;
    let retry;
    let activeTransition;
    let boardBindings = new AbortController();
    let waitForBoardMove = typeof bindTaskBoard === "function" ? bindTaskBoard(region, boardBindings.signal) : null;

    // BAGIAN | Animasikan area hasil saat berpindah tampilan
    async function renderView(update, switchingView, signal) {
        if (!switchingView || reducedMotion.matches) {
            update();
            return;
        }
        if (!document.startViewTransition) {
            update();
            region.querySelector("[data-task-view-content]").classList.add("task-view-entering");
            return;
        }
        region.classList.add("task-view-switching");
        const transition = document.startViewTransition(update);
        activeTransition = transition;
        transition.ready.catch(() => {}); // Transisi dapat dilewati saat browser berpindah tab atau riwayat.
        const skip = () => transition.skipTransition();
        signal.addEventListener("abort", skip, { once: true });
        try {
            await transition.finished;
        } finally {
            signal.removeEventListener("abort", skip);
            if (activeTransition === transition) {
                activeTransition = null;
                region.classList.remove("task-view-switching");
            }
        }
    }

    // BAGIAN | Ambil hasil terbaru dari route Flask yang juga melayani navigasi biasa
    async function loadFilters(url, { fromHistory = false, focusId } = {}) {
        request?.abort();
        const current = new AbortController();
        request = current;
        region.inert = true;
        region.setAttribute("aria-busy", "true");
        status.textContent = "Memuat tampilan tugas.";
        error.hidden = true;
        let focusTarget;

        try {
            // A GET for the new filter must see a move already in progress.
            await waitForBoardMove?.();
            if (current.signal.aborted) return;
            const response = await fetch(url, { signal: current.signal, headers: { Accept: "text/html" } });
            if (current.signal.aborted) return;
            if (response.redirected || response.status === 401 || response.status === 403) {
                window.location.assign(response.redirected ? response.url : url);
                return;
            }
            if (!response.ok && response.status !== 422) throw new Error("Gagal memuat filter.");
            const page = new DOMParser().parseFromString(await response.text(), "text/html");
            const next = page.querySelector("[data-task-list-region]");
            if (current.signal.aborted) return;
            if (!next) throw new Error("Hasil filter tidak tersedia.");

            const advancedFilters = next.querySelector(".board-more-filters");
            if (advancedFilters && region.querySelector(".board-more-filters")?.open) advancedFilters.open = true;
            const nextView = next.dataset.taskListRegion;
            const switchingView = nextView !== region.dataset.taskListRegion;
            await renderView(() => {
                if (current.signal.aborted) return;
                if (!fromHistory && url.href !== window.location.href) window.history.pushState(null, "", url);
                boardBindings.abort();
                region.dataset.taskListRegion = nextView;
                region.replaceChildren(...next.childNodes);
                boardBindings = new AbortController();
                waitForBoardMove = typeof bindTaskBoard === "function" ? bindTaskBoard(region, boardBindings.signal) : null;
                bindTaskDeleteButtons(region);
            }, switchingView, current.signal);
            if (current.signal.aborted) return;
            const viewLabel = nextView === "board" ? "Board" : "Daftar";
            status.textContent = !response.ok ? "Periksa kembali nilai filter."
                : switchingView ? `Tampilan ${viewLabel} aktif.` : "Hasil filter tugas diperbarui.";
            if (response.status === 422) focusTarget = region.querySelector(".is-invalid");
        } catch {
            if (current.signal.aborted) return;
            status.textContent = "";
            retry = () => loadFilters(url, { fromHistory, focusId });
            error.hidden = false;
        } finally {
            if (request === current) {
                request = null;
                region.inert = false;
                region.removeAttribute("aria-busy");
                if (document.activeElement === document.body) {
                    (focusTarget ?? (focusId && document.getElementById(focusId)))?.focus({ preventScroll: true });
                }
            }
        }
    }

    // BAGIAN | Pengalih tampilan, filter, dan riwayat
    region.addEventListener("submit", (event) => {
        const form = event.target;
        if (!form.matches("[data-task-filter]")) return;
        event.preventDefault();
        const url = new URL(window.location.href);
        url.search = "";
        for (const [name, value] of new FormData(form)) {
            if (value) url.searchParams.append(name, value);
        }
        loadFilters(url, { focusId: document.activeElement.id || event.submitter?.id });
    });
    region.addEventListener("change", (event) => {
        if (event.target.matches("[data-board-overdue]")) event.target.form.requestSubmit();
    });
    document.addEventListener("click", (event) => {
        const link = event.target.closest("[data-task-view-link], [data-task-filter-link]");
        if (!link || event.defaultPrevented || event.button !== 0 ||
            event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
        event.preventDefault();
        if (link.matches('[data-task-view-link][aria-current="page"]') && link.href === window.location.href) return;
        loadFilters(new URL(link.href), { focusId: link.id || "search" });
    });
    window.addEventListener("popstate", () => {
        if (window.location.pathname === pagePath) loadFilters(new URL(window.location.href), { fromHistory: true });
    });
    error.querySelector("[data-task-filter-retry]").addEventListener("click", () => retry?.());
})();
