// Keep the cancel form outside the region replaced by polling.
const warning = document.querySelector("#poll-error");
const controller = new AbortController();
warning.nextElementSibling.addEventListener("submit", () => controller.abort());
async function poll() {
    const current = document.querySelector("[data-active]");
    if (!current || controller.signal.aborted) return;
    try {
        const response = await fetch(current.dataset.active, {
            cache: "no-store",
            signal: AbortSignal.any([controller.signal, AbortSignal.timeout(8000)])
        });
        if (!response.ok) throw Error("HTTP " + response.status);
        const page = new DOMParser().parseFromString(await response.text(), "text/html");
        const next = page.querySelector("[data-progress]");
        if (!next) throw Error("unexpected page");
        if (controller.signal.aborted) return;
        if (!next.hasAttribute("data-active")) return location.reload();
        current.replaceWith(next);
        warning.textContent = "";
    } catch (error) {
        if (controller.signal.aborted) return;
        warning.textContent = "Progress unavailable (" + error.message + "). ";
        if (/^HTTP 4(03|04|09)$/.test(error.message)) {
            warning.textContent += "Reload to check access and job status.";
            return;
        }
        warning.textContent += "Retrying…";
    }
    setTimeout(poll, 2000);
}
setTimeout(poll, 1500);
