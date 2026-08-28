import os
import sys
import io
import zipfile
import logging
import re
from flask import Flask, request, jsonify, send_from_directory, send_file
from flask_cors import CORS
def extract_test_data(test_model):
    """Extract test data from INPUT, TYPE, and NAVIGATE steps in the test model."""
    test_data = {}
    for step in test_model:
        action = step.get("action", "").upper()
        target = step.get("target")
        value = step.get("value")
        if target and value:
            # Clean the target to make a valid key (same as in code_generator)
            key = re.sub(r'[^a-zA-Z0-9_]', '_', target).strip('_')
            # Avoid empty keys
            if key:
                # Store as lowercase for consistency with access patterns
                test_data[key.lower()] = value
    return test_data
from dotenv import load_dotenv

# Load env variables
load_dotenv()

# Add backend directory to sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(os.path.dirname(BASE_DIR), "frontend")
sys.path.insert(0, BASE_DIR)

from engines.nlp_engine import parse_test_intent
from engines.locator_engine import resolve_locators
from engines.code_generator import generate_pyplaywright_bundle

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

app = Flask(__name__, static_folder=FRONTEND_DIR)
CORS(app)

@app.route("/")
def serve_index():
    return send_from_directory(FRONTEND_DIR, "index.html")

@app.route("/<path:path>")
def serve_static(path):
    if os.path.exists(os.path.join(FRONTEND_DIR, path)):
        return send_from_directory(FRONTEND_DIR, path)
    return send_from_directory(FRONTEND_DIR, "index.html")

@app.route("/api/health", methods=["GET"])
def health_check():
    return jsonify({
        "status": "online",
        "service": "AITS - AI Test Script Generator",
        "version": "1.0.0"
    })

@app.route("/api/parse", methods=["POST"])
def parse_intent_endpoint():
    """Parses natural language prompt into structured steps."""
    try:
        data = request.get_json() or {}
        intent = data.get("intent", "").strip()
        config = data.get("aiConfig") or {}

        if not intent:
            return jsonify({"status": "error", "message": "Test prompt cannot be empty"}), 400

        result = parse_test_intent(intent, config=config)
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error in /api/parse: {e}", exc_info=True)
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/resolve-locators", methods=["POST"])
def resolve_locators_endpoint():
    """Resolves live DOM locators using Playwright & heuristics."""
    try:
        data = request.get_json() or {}
        test_model = data.get("testModel") or []
        target_url = data.get("targetUrl", "")
        config = data.get("aiConfig") or {}
        live_browser = data.get("liveBrowser", True)

        locator_map = resolve_locators(test_model, target_url, config=config, live_browser=live_browser)
        return jsonify({"status": "success", "locatorMap": locator_map})
    except Exception as e:
        logger.error(f"Error in /api/resolve-locators: {e}", exc_info=True)
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/generate", methods=["POST"])
def full_generate_endpoint():
    """
    Complete end-to-end generation endpoint:
    Accepts natural language intent OR pre-parsed testModel + locatorMap.
    """
    try:
        data = request.get_json() or {}
        intent = data.get("intent", "").strip()
        file_name = data.get("fileName", "").strip()
        config = data.get("aiConfig") or {}
        live_browser = data.get("liveBrowser", True)

        test_model = data.get("testModel")
        target_url = data.get("targetUrl")
        feature_name = data.get("featureName")
        module_name = data.get("moduleName")

        # Step 1: Parse Intent if testModel not provided
        if not test_model:
            if not intent:
                return jsonify({"status": "error", "message": "Intent or testModel required"}), 400

            logger.info("Executing Stage 1: NLP Intent Parsing...")
            nlp_res = parse_test_intent(intent, config=config)

            if nlp_res.get("status") == "missing_dependencies":
                return jsonify(nlp_res)

            test_model = nlp_res.get("testModel", [])
            target_url = target_url or nlp_res.get("targetUrl", "")
            feature_name = feature_name or nlp_res.get("featureName", "AutomatedTest")
            module_name = module_name or nlp_res.get("moduleName", "generated_module")

            # Extract test data from test_model
            test_data = extract_test_data(test_model)

        # Step 2: Determine base module name
        base_name = file_name or module_name or "login"

        # Step 3: Resolve Locators
        logger.info(f"Executing Stage 2: DOM & Locator Resolution (live={live_browser})...")
        locator_map = data.get("locatorMap")
        if not locator_map:
            locator_map = resolve_locators(test_model, target_url, config=config, live_browser=live_browser)

        # Step 4: Synthesize PyPlaywright POM Code
        logger.info("Executing Stage 3: PyPlaywright Code Generation...")
        bundle = generate_pyplaywright_bundle(
            test_model=test_model,
            locator_map=locator_map,
            base_name=base_name,
            feature_name=feature_name,
            test_data=test_data
        )

        return jsonify({
            "status": "success",
            "testModel": test_model,
            "locatorMap": locator_map,
            "targetUrl": target_url,
            "bundle": bundle
        })

    except Exception as e:
        logger.error(f"Error in /api/generate: {e}", exc_info=True)
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/download-zip", methods=["POST"])
def download_zip_endpoint():
    """Packages generated files into a ready-to-use zip bundle matching PyPlaywright."""
    try:
        data = request.get_json() or {}
        files = data.get("files") or {}
        module_name = data.get("moduleName", "aits_playwright_test")

        memory_file = io.BytesIO()
        with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zf:
            for key, file_info in files.items():
                rel_path = file_info.get("relativePath") or file_info.get("fileName")
                code_content = file_info.get("code", "")
                if rel_path and code_content:
                    zf.writestr(rel_path, code_content)

        memory_file.seek(0)
        return send_file(
            memory_file,
            download_name=f"{module_name}_playwright_pom.zip",
            as_attachment=True,
            mimetype="application/zip"
        )
    except Exception as e:
        logger.error(f"Error in /api/download-zip: {e}", exc_info=True)
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5005))
    logger.info(f"Starting AITS Backend Server at http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, debug=True)