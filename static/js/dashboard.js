// FILE | Memuat dan menampilkan data Dashboard

"use strict";

(() => {
    const dashboard = document.querySelector("[data-dashboard]");
    if (!dashboard) return;
    const find = (selector) => dashboard.querySelector(selector);
    const refresh = find("[data-dashboard-refresh]");
    const content = find("[data-dashboard-content]");
    const status = find("[data-dashboard-status]");
    const error = find("[data-dashboard-error]");
    const keys = ["total", "to_do", "in_progress", "done", "overdue"];
    const statusLabels = { to_do: "To Do", in_progress: "In Progress", done: "Done" };
    const labelColors = new Set(["blue", "green", "purple", "orange", "red", "teal"]);
    const number = new Intl.NumberFormat("id-ID");
    const statusKeys = ["to_do", "in_progress", "done"];
    const displayed = new Map();
    let statsFrame = null;
    let hasData = false;
    let loading = false;

    // BAGIAN | Angka dan segmen bergerak bersama dari nilai yang terlihat
    function animateStatistics(data) {
        const percent = value => `${number.format(Math.round(value))}%`;
        const fields = keys.map(key => ({
            element: find(`[data-count="${key}"]`), value: data[key],
            paint: (element, value) => { element.textContent = number.format(Math.round(value)); },
        }));
        const paintPercent = (element, value) => { element.textContent = percent(value); };
        for (const key of statusKeys) {
            const value = data.total ? (data[key] / data.total) * 100 : 0;
            fields.push(
                { element: find(`[data-percentage="${key}"]`), value, paint: paintPercent },
                {
                    element: find(`[data-segment="${key}"]`), value,
                    paint: (element, width) => { element.style.width = `${width}%`; },
                }
            );
        }
        fields.push({
            element: find("[data-completion-rate]"),
            value: data.total ? (data.done / data.total) * 100 : 0,
            paint: paintPercent,
        });
        for (const field of fields) field.from = displayed.get(field.element) ?? 0;
        if (statsFrame !== null) {
            window.cancelAnimationFrame(statsFrame);
            statsFrame = null;
        }
        function paint(progress) {
            for (const { element, from, value, paint: draw } of fields) {
                const current = progress === 1 ? value : from + (value - from) * progress;
                draw(element, current);
                displayed.set(element, current);
            }
        }
        if (!window.requestAnimationFrame || window.matchMedia("(prefers-reduced-motion: reduce)").matches
                || fields.every(field => field.from === field.value)) {
            paint(1);
            return;
        }
        let started;
        function frame(now) {
            started ??= now;
            const time = Math.min((now - started) / 580, 1);
            paint(1 - (1 - time) ** 3);
            statsFrame = time < 1 ? window.requestAnimationFrame(frame) : null;
        }
        statsFrame = window.requestAnimationFrame(frame);
    }

    // BAGIAN | Kartu tugas terbaru
    function renderRecent(tasks) {
        const list = find("[data-recent-tasks]");
        const message = find("[data-recent-message]");
        const rows = tasks.map((task) => {
            const row = document.createElement("li");
            const link = document.createElement("a");
            const header = document.createElement("div");
            const reference = document.createElement("span");
            const title = document.createElement("span");
            const status = document.createElement("span");
            const arrow = document.createElement("span");
            link.href = `/tasks/${task.id}`;
            link.className = `recent-task-card recent-task-${task.status}`;
            header.className = "recent-task-header";
            reference.className = "recent-task-reference";
            reference.textContent = `TF-${String(task.id).padStart(4, "0")}`;
            title.className = "recent-task-title";
            title.textContent = task.title;
            status.className = `status-pill status-${task.status}`;
            status.textContent = statusLabels[task.status];
            arrow.className = "recent-task-arrow";
            arrow.setAttribute("aria-hidden", "true");
            arrow.textContent = "Buka detail →";
            header.append(reference, status);
            link.append(header, title);
            if (task.labels?.length) {
                const badges = document.createElement("div");
                badges.className = "task-labels";
                for (const label of task.labels) {
                    const badge = document.createElement("span");
                    badge.className = `task-label label-color-${label.color}`;
                    badge.textContent = label.name;
                    badges.append(badge);
                }
                link.append(badges);
            }
            link.append(arrow);
            row.append(link);
            return row;
        });
        list.replaceChildren(...rows);
        list.hidden = !rows.length;
        message.hidden = Boolean(rows.length);
        message.textContent = "Belum ada tugas.";
    }

    // BAGIAN | Validasi dan tampilan statistik
    function render(data) {
        // Reject an incomplete response before changing any displayed values.
        const recent = data?.recent_tasks ?? [];
        if (!data || keys.some((key) => !Number.isSafeInteger(data[key]) || data[key] < 0)
            || data.to_do + data.in_progress + data.done !== data.total
            || data.overdue > data.to_do + data.in_progress
            || !Array.isArray(recent)
            || recent.some((task) => !task || !Number.isSafeInteger(task.id) || task.id < 1
                || typeof task.title !== "string" || !Object.hasOwn(statusLabels, task.status)
                || (task.labels !== undefined && (!Array.isArray(task.labels)
                    || task.labels.some(label => !label || typeof label.name !== "string" || !labelColors.has(label.color)))))
            || !Number.isFinite(Date.parse(data.updated_at))) {
            throw new Error("Invalid statistics response");
        }
        find("[data-dashboard-placeholder]").hidden = true;
        find("[data-dashboard-empty]").hidden = data.total !== 0;
        find("[data-composition]").hidden = data.total === 0;
        animateStatistics(data);
        find("[data-completion-detail]").textContent = `${number.format(data.done)} dari ${number.format(data.total)} tugas`;
        find("[data-overdue-summary]").textContent = data.total === 0 ? "Belum ada deadline untuk diperiksa."
            : data.overdue === 0 ? "Tidak ada tugas yang terlambat."
            : `${number.format(data.overdue)} tugas melewati deadline dan perlu ditinjau.`;
        dashboard.classList.toggle("has-overdue", data.overdue > 0);
        const time = new Intl.DateTimeFormat("id-ID", { timeZone: "Asia/Jakarta", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit" }).format(new Date(data.updated_at));
        status.textContent = `Diperbarui ${time} WIB`;
        renderRecent(recent);
        hasData = true;
    }

    // BAGIAN | Muat ulang, tangani sesi habis, dan tampilkan error
    async function load() {
        if (loading) return;
        loading = true;
        refresh.disabled = true;
        content.setAttribute("aria-busy", "true");
        dashboard.classList.add("is-loading");
        error.hidden = true;
        status.textContent = "Memperbarui statistik…";
        try {
            const { response, result } = await requestJSON(dashboard.dataset.endpoint);
            if (response.status === 401) {
                window.location.assign("/login");
                return;
            }
            if (!response.ok || !result?.success) throw new Error("Statistics unavailable");
            render(result.data);
        } catch {
            status.textContent = hasData ? "Pembaruan gagal · Angka terakhir masih ditampilkan" : "Statistik belum tersedia";
            error.textContent = "Statistik belum berhasil dimuat. Tekan Perbarui untuk mencoba lagi.";
            error.hidden = false;
            if (!hasData) {
                find("[data-dashboard-placeholder] p").textContent = "Ringkasan akan muncul setelah data berhasil dimuat.";
                find("[data-recent-message]").textContent = "Tugas terbaru belum berhasil dimuat.";
            }
        } finally {
            loading = false;
            refresh.disabled = false;
            content.setAttribute("aria-busy", "false");
            dashboard.classList.remove("is-loading");
        }
    }
    refresh.addEventListener("click", load);
    window.addEventListener("pageshow", (event) => { if (event.persisted) load(); });
    load();
})();
