
document.addEventListener("DOMContentLoaded", function () {
    // ==================== HTML ELEMENTS ====================

    const fileInput = document.getElementById("fileInput");
    const uploadBtn = document.getElementById("uploadBtn");
    const uploadStatus = document.getElementById("uploadStatus");

    const datasetInfo = document.getElementById("datasetInfo");
    const fileName = document.getElementById("fileName");
    const rowCount = document.getElementById("rowCount");
    const columnCount = document.getElementById("columnCount");
    const columnNames = document.getElementById("columnNames");

    const questionInput = document.getElementById("questionInput");
    const analyzeBtn = document.getElementById("analyzeBtn");
    const status = document.getElementById("status");

    const answerBox = document.getElementById("answerBox");
    const chartContainer = document.getElementById("chartContainer");

    const saveBtn = document.getElementById("saveBtn");
    const saveStatus = document.getElementById("saveStatus");

    let uploaded = false;
    let lastReport = "";

    // ==================== HELPER FUNCTIONS ====================

    function showMessage(element, message, type = "") {
        if (!element) return;

        element.textContent = message;
        element.className = type;
    }

    async function readResponse(response) {
        const contentType = response.headers.get("content-type") || "";

        if (!contentType.includes("application/json")) {
            const body = await response.text();

            throw new Error(
                "Server returned an unexpected response. " +
                "Check Flask terminal. " +
                body.slice(0, 150)
            );
        }

        return await response.json();
    }

    function getAnswerText(data) {
        const value = data.answer ?? data.message ?? data.error ?? "";

        if (typeof value === "string") {
            return value;
        }

        return JSON.stringify(value, null, 2);
    }

    // ==================== FILE SELECTION ====================

    if (!fileInput || !uploadBtn || !uploadStatus) {
        console.error(
            "Upload elements missing. Check index.html IDs: " +
            "fileInput, uploadBtn, uploadStatus."
        );
        return;
    }

    fileInput.addEventListener("change", function () {
        const file = fileInput.files[0];

        if (file) {
            showMessage(
                uploadStatus,
                "Selected file: " + file.name
            );
        } else {
            showMessage(uploadStatus, "No file selected.");
        }
    });

    // ==================== UPLOAD DATASET ====================

    uploadBtn.addEventListener("click", async function () {
        const file = fileInput.files[0];

        if (!file) {
            showMessage(
                uploadStatus,
                "Please select a file first.",
                "error"
            );
            return;
        }

        const extension = file.name.split(".").pop().toLowerCase();
        const allowedExtensions = ["csv", "xlsx", "xls"];

        if (!allowedExtensions.includes(extension)) {
            showMessage(
                uploadStatus,
                "Please select a CSV, XLSX, or XLS file.",
                "error"
            );
            return;
        }

        if (file.size > 20 * 1024 * 1024) {
            showMessage(
                uploadStatus,
                "File is too large. Maximum size is 20 MB.",
                "error"
            );
            return;
        }

        const formData = new FormData();
        formData.append("file", file);

        uploadBtn.disabled = true;
        uploadBtn.textContent = "Uploading...";

        showMessage(uploadStatus, "Uploading dataset...");

        try {
            const response = await fetch("/upload", {
                method: "POST",
                body: formData
            });

            const data = await readResponse(response);

            if (!response.ok) {
                throw new Error(data.error || "Upload failed.");
            }

            uploaded = true;
            lastReport = "";

            fileName.textContent = data.filename || file.name;
            rowCount.textContent = data.rows ?? 0;
            columnCount.textContent = data.columns ?? 0;

            const names = Array.isArray(data.column_names)
                ? data.column_names
                : [];

            columnNames.textContent = names.length
                ? names.join(", ")
                : "No column names returned.";

            if (datasetInfo) {
                datasetInfo.hidden = false;
            }

            answerBox.textContent =
                "Dataset uploaded successfully. Ask a question to begin.";

            chartContainer.replaceChildren();

            showMessage(status, "");
            showMessage(saveStatus, "");

            showMessage(
                uploadStatus,
                data.message || "Dataset uploaded successfully!",
                "success"
            );

        } catch (error) {
            uploaded = false;

            showMessage(
                uploadStatus,
                error.message || "Unable to upload dataset.",
                "error"
            );

            console.error("Upload error:", error);

        } finally {
            uploadBtn.disabled = false;
            uploadBtn.textContent = "Upload Dataset";
        }
    });

    // ==================== QUICK QUESTIONS ====================

    document.querySelectorAll(".quick-question").forEach(function (button) {
        button.addEventListener("click", function () {
            questionInput.value = button.dataset.question || "";
            questionInput.focus();
        });
    });

    // ==================== ANALYZE DATA ====================

    analyzeBtn.addEventListener("click", async function () {
        if (!uploaded) {
            showMessage(
                status,
                "Please upload a dataset first.",
                "error"
            );
            return;
        }

        const question = questionInput.value.trim();

        if (!question) {
            showMessage(
                status,
                "Please enter a question.",
                "error"
            );
            questionInput.focus();
            return;
        }

        analyzeBtn.disabled = true;
        analyzeBtn.textContent = "Analyzing...";

        showMessage(status, "Analyzing your dataset...");

        answerBox.textContent = "Please wait...";
        chartContainer.replaceChildren();
        showMessage(saveStatus, "");
        lastReport = "";

        try {
            const response = await fetch("/ask", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ question: question })
            });

            const data = await readResponse(response);

            if (!response.ok) {
                throw new Error(
                    data.error || data.answer || "Analysis failed."
                );
            }

            let answer = getAnswerText(data);

            // Detect Markdown image:
            // ![Chart description](/static/charts/chart.png)
            const markdownImage = answer.match(
                /!\[([^\]]*)\]\(([^)]+)\)/
            );

            let chartUrl = data.chart_url || null;
            let chartAlt = "Generated data analysis chart";

            if (markdownImage) {
                chartAlt = markdownImage[1] || chartAlt;
                chartUrl = chartUrl || markdownImage[2];
            }

            answerBox.textContent = answer.replace(
                /!\[([^\]]*)\]\(([^)]+)\)/g,
                ""
            ).trim();

            // ==================== DISPLAY CHART ====================

            if (chartUrl) {
                // Only allow local chart paths or trusted HTTP URLs.
                const validLocalPath =
                    chartUrl.startsWith("/static/");

                const validHttpUrl =
                    /^https?:\/\//i.test(chartUrl);

                if (validLocalPath || validHttpUrl) {
                    const image = document.createElement("img");

                    image.src = chartUrl;
                    image.alt = chartAlt;
                    image.style.display = "block";
                    image.style.maxWidth = "100%";
                    image.style.height = "auto";
                    image.style.marginTop = "18px";
                    image.style.borderRadius = "10px";

                    image.addEventListener("error", function () {
                        const errorMessage =
                            document.createElement("p");

                        errorMessage.textContent =
                            "Chart URL was returned, but the image " +
                            "could not be loaded. Check the Flask " +
                            "static folder and chart path.";

                        errorMessage.className = "error";
                        chartContainer.appendChild(errorMessage);
                    });

                    chartContainer.appendChild(image);
                }
            }

            // Keep report content for the Save Report button.
            lastReport = [
                "AI DATA ANALYST REPORT",
                "======================",
                "",
                "Question: " + question,
                "",
                "Answer:",
                answerBox.textContent,
                chartUrl ? "\nChart URL: " + chartUrl : ""
            ].join("\n");

            showMessage(status, "Analysis completed.", "success");

        } catch (error) {
            answerBox.textContent =
                error.message || "Unable to analyze your question.";

            showMessage(
                status,
                "Analysis failed. Check the error above.",
                "error"
            );

            console.error("Analysis error:", error);

        } finally {
            analyzeBtn.disabled = false;
            analyzeBtn.textContent = "Analyze Data";
        }
    });

    // ==================== SAVE REPORT ====================

    saveBtn.addEventListener("click", async function () {
        if (!lastReport.trim()) {
            showMessage(
                saveStatus,
                "Please analyze your dataset before saving a report.",
                "error"
            );
            return;
        }

        saveBtn.disabled = true;
        saveBtn.textContent = "Saving...";

        try {
            const response = await fetch("/save-report", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    content: lastReport
                })
            });

            const data = await readResponse(response);

            if (!response.ok) {
                throw new Error(
                    data.error || "Unable to save report."
                );
            }

            showMessage(
                saveStatus,
                (data.message || "Report saved successfully!") +
                (data.filename ? " File: " + data.filename : ""),
                "success"
            );

        } catch (error) {
            showMessage(
                saveStatus,
                error.message || "Unable to save report.",
                "error"
            );

            console.error("Save report error:", error);

        } finally {
            saveBtn.disabled = false;
            saveBtn.textContent = "Save Report";
        }
    });
});
