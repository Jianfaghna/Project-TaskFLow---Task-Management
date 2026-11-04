// FILE | Perpindahan kartu antar kolom Board

"use strict";

// BAGIAN | Inisialisasi kartu pada hasil yang baru ditampilkan
function bindTaskBoard(region, signal) {
    const board = region.querySelector("[data-task-board]");
    if (!board) return;
    board.classList.add("board-interactive");
    const dragHint = region.querySelector("[data-board-drag-hint]");
    const results = region.querySelector("[data-board-results]");
    const totalCount = region.querySelector("[data-board-total]");
    const emptyResults = region.querySelector("[data-board-empty-results]");
    const announcement = region.querySelector("[data-board-announcement]");
    const toastTemplate = region.querySelector("[data-board-move-toast]");
    const appliedUrl = new URL(window.location.href);
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const hasDragPointer = window.matchMedia("(any-hover: hover) and (any-pointer: fine)");
    const columns = [...board.querySelectorAll(".board-column")];
    const forms = board.querySelectorAll("[data-board-status-form]");
    const cardAnimations = new WeakMap();
    let moving = false;
    let activeToast;
    let pendingMove;
    signal.addEventListener("abort", () => activeToast?.remove(), { once: true });

    // BAGIAN | Perbarui jumlah dan kondisi kosong dari kartu yang sedang terlihat
    function updateCounts() {
        let total = 0;
        for (const column of columns) {
            const count = column.querySelectorAll("[data-board-card]").length;
            column.querySelector(".board-column-count").textContent = `${count} tugas`;
            column.querySelector(".board-column-empty").hidden = count > 0;
            total += count;
        }
        totalCount.textContent = total;
        dragHint.hidden = total === 0;
        if (emptyResults) emptyResults.hidden = total > 0;
    }
    updateCounts();

    // BAGIAN | Animasikan kartu yang berubah posisi setelah drop tersimpan
    function animateCard(card, keyframes, duration) {
        cardAnimations.get(card)?.cancel();
        cardAnimations.set(card, card.animate(keyframes, { duration, easing: "ease-out" }));
    }

    function animateNeighbors(previousPositions) {
        // Read the new positions before writing any animation styles.
        const offsets = [];
        for (const [card, previousTop] of previousPositions) {
            cardAnimations.get(card)?.cancel();
            offsets.push([card, previousTop - (card.getBoundingClientRect().top + window.scrollY)]);
        }
        for (const [card, offset] of offsets) {
            if (Math.abs(offset) < 1) continue;
            animateCard(card, [{ transform: `translateY(${offset}px)` }, { transform: "translateY(0)" }], 180);
        }
    }

    // BAGIAN | Pindahkan kartu yang sudah tersimpan dan pertahankan urutan tugas terbaru
    function placeCard(card, column, task) {
        const deadline = card.querySelector("[data-board-deadline]");
        deadline.hidden = !task.due_date;
        deadline.querySelector("[data-board-date]").textContent = task.due_date
            ? task.due_date.split("-").reverse().join("/")
            : "";
        deadline.querySelector(".deadline-value").classList.toggle("deadline-overdue", task.is_overdue);
        deadline.querySelector(".overdue-label").hidden = !task.is_overdue;

        const content = column.querySelector(".board-column-content");
        const nextCard = [...content.querySelectorAll("[data-board-card]")].find((other) =>
            card.dataset.createdAt > other.dataset.createdAt ||
            (card.dataset.createdAt === other.dataset.createdAt && task.id > Number(other.dataset.taskId))
        );
        content.insertBefore(card, nextCard ?? content.querySelector(".board-column-empty"));
        if (!reducedMotion.matches) {
            animateCard(card,
                [{ opacity: .65, transform: "translateY(10px)" }, { opacity: 1, transform: "translateY(0)" }],
                210
            );
        }
    }

    // BAGIAN | Konfirmasi perpindahan dan tautan saat kartu tersembunyi oleh filter
    function announceMove(label, statusFilteredOut, overdueFilteredOut) {
        const toast = toastTemplate.content.firstElementChild.cloneNode(true);
        const message = `Tugas dipindahkan ke ${label}.`;
        toast.querySelector("[data-board-move-message]").textContent = message;
        announcement.textContent = message;
        if (statusFilteredOut || overdueFilteredOut) {
            const url = new URL(appliedUrl);
            if (statusFilteredOut) url.searchParams.delete("status");
            if (overdueFilteredOut) url.searchParams.delete("overdue");
            const link = toast.querySelector("a");
            link.href = url;
            link.textContent = overdueFilteredOut ? "Lihat di Board" : "Lihat semua status";
            link.dataset.taskFilterLink = "";
            link.hidden = false;
            announcement.textContent += " Kartu berada di luar hasil filter aktif.";
        }
        activeToast?.remove();
        document.body.append(toast);
        activeToast = toast;
        window.TaskFlowUI.dismissTaskToast(toast);
    }

    // BAGIAN | Simpan status melalui API sebelum memindahkan kartu
    async function moveCard(form, targetColumn, fromDrag = false) {
        const status = form.elements.namedItem("status");
        const newStatus = targetColumn?.dataset.status;
        const option = [...status.options].find((item) => item.value === newStatus);
        if (moving || !option || option.disabled) return;

        const card = form.closest("[data-board-card]");
        const moveOptions = form.closest(".board-move-options");
        const submit = form.querySelector('[type="submit"]');
        const error = card.querySelector(".board-move-error");
        const restoreFocus = form.contains(document.activeElement);
        function showMoveError(message) {
            error.classList.remove("is-reserved");
            error.textContent = message;
            error.hidden = false;
            error.scrollIntoView({ block: "nearest" });
        }

        if (fromDrag && !error.hidden) error.classList.add("is-reserved");
        else error.hidden = true;
        moving = true;
        status.disabled = true;
        for (const button of board.querySelectorAll('[data-board-status-form] button[type="submit"]')) button.disabled = true;
        form.setAttribute("aria-busy", "true");
        if (!fromDrag) submit.textContent = "Memindahkan…";
        let leaving = false;
        let moved = false;
        try {
            const { response, result } = await requestJSON(form.action, "PATCH", { status: newStatus });
            if (response.status === 401) {
                window.location.assign("/login");
                leaving = true;
                return;
            }
            const task = result?.data?.task;
            if (response.ok && result?.success && task?.status === newStatus
                && task.id === Number(card.dataset.taskId) && typeof task.is_overdue === "boolean") {
                const filters = appliedUrl.searchParams;
                const filterStatus = filters.get("status");
                const statusFilteredOut = filterStatus && filterStatus !== newStatus;
                const overdueFilteredOut = filters.get("overdue") === "1" && !task.is_overdue;
                const hiddenByFilter = statusFilteredOut || overdueFilteredOut;
                const previousPositions = new Map();
                if (fromDrag && !reducedMotion.matches) {
                    const affectedColumns = [card.closest(".board-column")];
                    if (!hiddenByFilter) affectedColumns.push(targetColumn);
                    for (const column of affectedColumns) {
                        for (const neighbor of column.querySelectorAll("[data-board-card]")) {
                            if (neighbor !== card) previousPositions.set(neighbor, neighbor.getBoundingClientRect().top + window.scrollY);
                        }
                    }
                }
                error.hidden = true;
                error.classList.remove("is-reserved");
                if (hiddenByFilter) {
                    card.remove();
                } else {
                    card.classList.remove("is-dragging");
                    placeCard(card, targetColumn, task);
                    status.value = "";
                    for (const item of status.options) {
                        item.disabled = item.hidden = item.value === newStatus;
                    }
                    if (hasDragPointer.matches) moveOptions.open = false;
                }
                updateCounts();
                animateNeighbors(previousPositions);
                announceMove(option.textContent, statusFilteredOut, overdueFilteredOut);
                moved = true;
                return;
            }
            if (response.status >= 500 || response.ok) {
                showMoveError("Hasil perpindahan belum bisa dipastikan. Muat ulang Board untuk memeriksa status tugas.");
            } else {
                showMoveError(result?.error?.message || "Status gagal dipindahkan. Muat ulang Board dan coba lagi.");
            }
        } catch {
            showMoveError("Koneksi ke server terputus. Setelah tersambung, muat ulang Board untuk memeriksa status tugas.");
        } finally {
            if (!leaving) {
                moving = false;
                status.disabled = false;
                for (const button of board.querySelectorAll('[data-board-status-form] button[type="submit"]')) button.disabled = false;
                submit.textContent = "Pindah status";
                form.removeAttribute("aria-busy");
                if (restoreFocus) {
                    if (!card.isConnected) results.focus();
                    else {
                        const focusTarget = moveOptions.open ? status : moveOptions.querySelector("summary");
                        focusTarget.focus({ preventScroll: true });
                        if (moved) card.scrollIntoView({ block: "nearest", behavior: reducedMotion.matches ? "auto" : "smooth" });
                    }
                }
            }
        }
    }

    for (const form of forms) {
        form.addEventListener("submit", (event) => {
            event.preventDefault();
            if (moving) return;
            const selected = form.elements.namedItem("status").value;
            pendingMove = moveCard(form, columns.find((column) => column.dataset.status === selected));
        });
        form.closest(".board-move-options").hidden = false;
    }
    function syncMoveOptions() {
        for (const details of board.querySelectorAll(".board-move-options")) details.open = !hasDragPointer.matches;
    }
    hasDragPointer.addEventListener("change", syncMoveOptions, { signal });
    syncMoveOptions();

    // BAGIAN | Drag-and-drop dengan pegangan kartu pada perangkat pointer
    let draggedCard = null;
    let dropColumn = null;

    function setDragPreview(event, card) {
        const bounds = card.getBoundingClientRect();
        let preview = card;
        if (!reducedMotion.matches) {
            preview = card.cloneNode(true);
            preview.removeAttribute("data-board-card");
            preview.removeAttribute("data-task-id");
            for (const element of preview.querySelectorAll("[id]")) element.removeAttribute("id");
            preview.inert = true;
            preview.setAttribute("aria-hidden", "true");
            preview.classList.add("board-drag-preview");
            Object.assign(preview.style, {
                left: `${bounds.left}px`,
                top: `${bounds.top}px`,
                width: `${bounds.width}px`,
            });
            card.parentElement.append(preview);
            window.requestAnimationFrame(() => preview.remove());
        }
        event.dataTransfer.setDragImage(preview, event.clientX - bounds.left, event.clientY - bounds.top);
    }

    function highlightColumn(column) {
        if (column === dropColumn) return;
        dropColumn?.classList.remove("is-drop-target");
        dropColumn = column;
        dropColumn?.classList.add("is-drop-target");
    }

    function endDrag() {
        highlightColumn(null);
        draggedCard?.classList.remove("is-dragging");
        draggedCard = null;
    }

    function destination(event) {
        const column = event.target.closest(".board-column");
        return column !== draggedCard.closest(".board-column") ? column : null;
    }

    board.addEventListener("dragstart", (event) => {
        const handle = event.target.closest("[data-board-drag]");
        if (!handle) return;
        if (moving) {
            event.preventDefault();
            return;
        }
        draggedCard = handle.closest("[data-board-card]");
        event.dataTransfer.effectAllowed = "move";
        event.dataTransfer.setData("text/plain", draggedCard.querySelector(".task-reference").textContent);
        setDragPreview(event, draggedCard);
        draggedCard.classList.add("is-dragging");
    });
    board.addEventListener("dragover", (event) => {
        if (!draggedCard) return;
        const column = destination(event);
        highlightColumn(column);
        if (column) {
            event.preventDefault();
            event.dataTransfer.dropEffect = "move";
        }
    });
    board.addEventListener("dragleave", (event) => {
        if (!dropColumn?.contains(event.relatedTarget)) highlightColumn(null);
    });
    board.addEventListener("drop", (event) => {
        if (!draggedCard) return;
        event.preventDefault();
        const column = destination(event);
        const card = draggedCard;
        const form = card.querySelector("[data-board-status-form]");
        endDrag();
        if (column && !moving) {
            card.classList.add("is-dragging");
            column.classList.add("is-drop-target");
            pendingMove = moveCard(form, column, true).finally(() => {
                card.classList.remove("is-dragging");
                column.classList.remove("is-drop-target");
            });
        }
    });
    board.addEventListener("dragend", endDrag);
    return () => pendingMove;
}
