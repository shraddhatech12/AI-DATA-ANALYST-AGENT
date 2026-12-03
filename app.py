
import os
import json
import uuid
import pandas as pd

from flask import Flask, render_template, request, jsonify
from werkzeug.utils import secure_filename

from agent import ask_agent


# ---------------- APP CONFIGURATION ----------------

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
REPORT_FOLDER = os.path.join(BASE_DIR, "reports")

ALLOWED_EXTENSIONS = {"csv", "xlsx", "xls"}
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(REPORT_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE

# Dataset currently selected by the user
current_df = None
current_filename = None


# ---------------- HELPER FUNCTIONS ----------------

def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def load_dataset(filepath):
    extension = filepath.rsplit(".", 1)[1].lower()

    if extension == "csv":
        # Try automatic encoding detection fallback
        try:
            return pd.read_csv(filepath, encoding="utf-8-sig")
        except UnicodeDecodeError:
            return pd.read_csv(filepath, encoding="latin-1")

    elif extension in {"xlsx", "xls"}:
        return pd.read_excel(filepath)

    raise ValueError("Unsupported file format.")


# ---------------- HOME PAGE ----------------

@app.route("/")
def index():
    return render_template("index.html")


# ---------------- UPLOAD DATASET ----------------

@app.route("/upload", methods=["POST"])
def upload_file():
    global current_df, current_filename

    if "file" not in request.files:
        return jsonify({
            "success": False,
            "error": "File field not found. Check your HTML input name."
        }), 400

    file = request.files["file"]

    if not file or file.filename == "":
        return jsonify({
            "success": False,
            "error": "Please select a dataset before uploading."
        }), 400

    if not allowed_file(file.filename):
        return jsonify({
            "success": False,
            "error": "Invalid file type. Upload CSV, XLSX, or XLS."
        }), 400

    try:
        # Create a unique filename to avoid overwriting other uploads
        original_filename = secure_filename(file.filename)

        if not original_filename:
            return jsonify({
                "success": False,
                "error": "Invalid filename."
            }), 400

        extension = original_filename.rsplit(".", 1)[1].lower()
        filename = f"dataset_{uuid.uuid4().hex[:8]}.{extension}"

        filepath = os.path.join(UPLOAD_FOLDER, filename)

        file.save(filepath)

        df = load_dataset(filepath)

        if df.empty:
            os.remove(filepath)
            return jsonify({
                "success": False,
                "error": "The uploaded dataset has no rows."
            }), 400

        # Remove fully empty rows and columns
        df = df.dropna(how="all").dropna(axis=1, how="all")

        if df.empty or len(df.columns) == 0:
            os.remove(filepath)
            return jsonify({
                "success": False,
                "error": "No usable data was found in this file."
            }), 400

        # Save active dataset only after successful loading
        current_df = df
        current_filename = original_filename

        print(
            f"Dataset uploaded: {original_filename} | "
            f"Rows: {len(df)} | Columns: {len(df.columns)}"
        )

        return jsonify({
            "success": True,
            "message": "Dataset uploaded successfully!",
            "filename": original_filename,
            "rows": int(df.shape[0]),
            "columns": int(df.shape[1]),
            "column_names": [str(col) for col in df.columns]
        }), 200

    except Exception as error:
        print("UPLOAD ERROR:", repr(error))

        return jsonify({
            "success": False,
            "error": f"Unable to read the dataset: {str(error)}"
        }), 400


# ---------------- ASK AI DATA ANALYST ----------------

@app.route("/ask", methods=["POST"])
def ask_question():
    if current_df is None:
        return jsonify({
            "error": "Please upload a dataset first."
        }), 400

    data = request.get_json(silent=True) or {}
    question = str(data.get("question", "")).strip()

    if not question:
        return jsonify({
            "error": "Please enter a question."
        }), 400

    try:
        result = ask_agent(current_df, question)

        if isinstance(result, dict):
            response = result.copy()

            chart_url = response.get("chart_url")

            if chart_url and isinstance(chart_url, str):
                if not chart_url.startswith(
                    ("http://", "https://", "/")
                ):
                    response["chart_url"] = "/" + chart_url

            return jsonify(response)

        return jsonify({"answer": str(result)})

    except Exception as error:
        print("AGENT ERROR:", repr(error))

        return jsonify({
            "error": f"Unable to process your question: {str(error)}"
        }), 500


# ---------------- SAVE REPORT ----------------

@app.route("/save-report", methods=["POST"])
def save_report():
    data = request.get_json(silent=True) or {}
    content = data.get("content", "")

    if isinstance(content, (dict, list)):
        content = json.dumps(
            content,
            indent=2,
            ensure_ascii=False
        )

    content = str(content).strip()

    if not content:
        return jsonify({
            "error": "There is no report content to save."
        }), 400

    try:
        filename = f"report_{uuid.uuid4().hex[:10]}.txt"
        filepath = os.path.join(REPORT_FOLDER, filename)

        with open(filepath, "w", encoding="utf-8") as report_file:
            report_file.write(content)

        return jsonify({
            "message": "Report saved successfully!",
            "filename": filename
        }), 200

    except Exception as error:
        print("SAVE REPORT ERROR:", repr(error))

        return jsonify({
            "error": f"Could not save report: {str(error)}"
        }), 500


# ---------------- ERROR HANDLERS ----------------

@app.errorhandler(413)
def file_too_large(error):
    return jsonify({
        "error": "File is too large. Maximum size is 20 MB."
    }), 413


@app.errorhandler(404)
def page_not_found(error):
    return jsonify({
        "error": "Requested route was not found."
    }), 404


# ---------------- RUN APPLICATION ----------------

if __name__ == "__main__":
    app.run(debug=True)
