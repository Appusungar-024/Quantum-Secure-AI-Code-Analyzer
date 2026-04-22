document.addEventListener("DOMContentLoaded", () => {
    const form = document.querySelector("[data-analysis-form]");
    const codeTextarea = document.getElementById("code");
    const fileInput = document.getElementById("file");
    const fileState = document.getElementById("file-state");
    const stats = document.getElementById("code-stats");
    const submitButton = document.querySelector("[data-submit-button]");
    const sampleButton = document.querySelector("[data-sample-code]");
    const clearButton = document.querySelector("[data-clear-input]");
    const sampleTemplate = document.getElementById("sample-code-template");
    const editorPanel = document.querySelector(".editor-panel");
    const llmToggle = document.getElementById("llm_enabled");
    const localToggle = document.getElementById("use_local");
    const overlay = document.querySelector("[data-loading-overlay]");

    const getCode = () => (codeTextarea ? codeTextarea.value : "");
    const hasFile = () => Boolean(fileInput && fileInput.files && fileInput.files.length > 0);

    const updateSubmitState = () => {
        if (!submitButton) {
            return;
        }
        submitButton.disabled = !hasFile() && getCode().trim().length === 0;
    };

    const updateStats = () => {
        if (!stats || !codeTextarea) {
            return;
        }

        const value = getCode();
        const lineCount = value.length ? value.split(/\r\n|\r|\n/).length : 0;
        const charCount = value.length;
        stats.textContent = `${lineCount} line${lineCount === 1 ? "" : "s"} / ${charCount} chars`;
    };

    const updateFileState = () => {
        if (!fileInput || !codeTextarea || !fileState) {
            return;
        }

        if (hasFile()) {
            const file = fileInput.files[0];
            codeTextarea.disabled = true;
            codeTextarea.placeholder = "File selected";
            fileState.textContent = `${file.name} (${Math.ceil(file.size / 1024)} KB)`;
            editorPanel?.classList.add("is-file-mode");
        } else {
            codeTextarea.disabled = false;
            codeTextarea.placeholder = "Paste Python code here";
            fileState.textContent = "No file selected";
            editorPanel?.classList.remove("is-file-mode");
        }

        updateSubmitState();
    };

    codeTextarea?.addEventListener("input", () => {
        updateStats();
        updateSubmitState();
    });

    fileInput?.addEventListener("change", () => {
        updateFileState();
    });

    sampleButton?.addEventListener("click", () => {
        if (!codeTextarea || !sampleTemplate) {
            return;
        }
        if (fileInput) {
            fileInput.value = "";
        }
        codeTextarea.disabled = false;
        codeTextarea.value = sampleTemplate.content.textContent.trim();
        codeTextarea.focus();
        updateFileState();
        updateStats();
    });

    clearButton?.addEventListener("click", () => {
        if (codeTextarea) {
            codeTextarea.disabled = false;
            codeTextarea.value = "";
        }
        if (fileInput) {
            fileInput.value = "";
        }
        updateFileState();
        updateStats();
    });

    llmToggle?.addEventListener("change", () => {
        if (!llmToggle.checked && localToggle) {
            localToggle.checked = false;
        }
    });

    localToggle?.addEventListener("change", () => {
        if (localToggle.checked && llmToggle) {
            llmToggle.checked = true;
        }
    });

    form?.addEventListener("submit", () => {
        submitButton?.setAttribute("disabled", "true");
        if (submitButton) {
            submitButton.textContent = "Analyzing...";
        }
        overlay?.classList.add("active");
        overlay?.setAttribute("aria-hidden", "false");
    });

    document.querySelectorAll("[data-tab-target]").forEach((button) => {
        button.addEventListener("click", () => {
            const target = button.getAttribute("data-tab-target");
            document.querySelectorAll("[data-tab-target]").forEach((item) => {
                item.classList.toggle("active", item === button);
            });
            document.querySelectorAll("[data-tab-panel]").forEach((panel) => {
                const isActive = panel.getAttribute("data-tab-panel") === target;
                panel.classList.toggle("active", isActive);
                panel.hidden = !isActive;
            });
        });
    });

    document.querySelectorAll("[data-copy-target]").forEach((button) => {
        const originalText = button.textContent;
        button.addEventListener("click", async () => {
            const targetId = button.getAttribute("data-copy-target");
            const target = targetId ? document.getElementById(targetId) : null;
            if (!target) {
                return;
            }

            const text = target.innerText;
            try {
                await navigator.clipboard.writeText(text);
                button.textContent = "Copied";
                window.setTimeout(() => {
                    button.textContent = originalText;
                }, 1400);
            } catch (error) {
                button.textContent = "Copy failed";
                window.setTimeout(() => {
                    button.textContent = originalText;
                }, 1400);
            }
        });
    });

    updateFileState();
    updateStats();
});
