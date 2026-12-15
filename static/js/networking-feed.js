document.addEventListener("submit", async (event) => {
    const form = event.target.closest("[data-like-form]");
    if (!form) {
        return;
    }

    event.preventDefault();

    const button = form.querySelector("[data-like-button]");
    const status = document.querySelector("[data-like-status]");
    if (!button || button.disabled) {
        return;
    }

    button.disabled = true;
    button.setAttribute("aria-busy", "true");
    if (status) {
        status.textContent = "";
    }

    try {
        const response = await fetch(form.action, {
            method: "POST",
            body: new FormData(form),
            credentials: "same-origin",
            headers: {
                Accept: "application/json",
                "X-Requested-With": "XMLHttpRequest",
            },
        });

        if (!response.ok || !response.headers.get("content-type")?.includes("application/json")) {
            throw new Error("The like request failed.");
        }

        const result = await response.json();
        if (typeof result.liked !== "boolean" || !Number.isInteger(result.like_count)) {
            throw new Error("The like response was invalid.");
        }

        const label = button.querySelector("[data-like-label]");
        const count = button.querySelector("[data-like-count]");
        const icon = button.querySelector("[data-like-icon]");
        label.textContent = result.liked ? "Unlike" : "Like";
        count.textContent = String(result.like_count);
        icon.textContent = result.liked ? "✓" : "+";
        button.classList.toggle("is-liked", result.liked);
        button.setAttribute("aria-pressed", String(result.liked));
        button.setAttribute(
            "aria-label",
            `${result.liked ? "Unlike" : "Like"} post, ${result.like_count} ${result.like_count === 1 ? "like" : "likes"}`,
        );

        if (status) {
            status.textContent = result.liked ? "Post liked." : "Like removed.";
        }
    } catch {
        if (status) {
            status.textContent = "Could not update your like. Please try again.";
        }
    } finally {
        button.disabled = false;
        button.removeAttribute("aria-busy");
    }
});
