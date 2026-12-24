// Refresh only the status while the job runs. Keep keyboard focus on Cancel.
async function poll() {
    try {
        const response = await fetch(location.pathname, {cache: "no-store"});
        if (response.status === 403) return location.reload();
        if (!response.ok) throw new Error();
        const page = new DOMParser().parseFromString(await response.text(), "text/html");
        const next = page.querySelector("[data-active]");
        if (!next) return location.reload();
        document.querySelector("[data-active]").replaceWith(next);
    } catch {
        document.querySelector("[data-active]").textContent = "Progress unavailable. Retrying…";
    }
    setTimeout(poll, 2000);
}
setTimeout(poll, 1500);
