import json
import re
from ai_gateway import generate_text, clean_json_response

SYSTEM_PROMPT = """You are a universal test automation Natural Language Processing (NLP) Engine.
Your job is to transform ANY unstructured human test description, scenario, or shorthand prompt into a structured, framework-agnostic JSON Interaction Model.

SUPPORTED ACTIONS:
- NAVIGATE: { "step": N, "action": "NAVIGATE", "target": "URL", "value": "https://..." }
- CLICK: { "step": N, "action": "CLICK", "target": "Target_Element_Name" }
- INPUT: { "step": N, "action": "INPUT", "target": "Field_Name", "value": "text to type" }
- SELECT: { "step": N, "action": "SELECT", "target": "Dropdown_Name", "value": "option to select" }
- ASSERT_VISIBLE: { "step": N, "action": "ASSERT_VISIBLE", "target": "Element_Name" }
- ASSERT_TEXT: { "step": N, "action": "ASSERT_TEXT", "target": "Element_Name", "value": "expected text" }
- SCREENSHOT: { "step": N, "action": "SCREENSHOT", "target": "Snapshot_Description" }
- WAIT: { "step": N, "action": "WAIT", "value": "seconds" }

CRITICAL RULES:
1. Return ONLY valid JSON, no conversational markdown explanations outside the JSON.
2. Clean all URLs: Remove surrounding quotes or punctuation.
3. Universal Intent Parsing:
   - If user provides composite phrases (e.g. "Login with A:1, B:2, C:3", "Enter shipping details name:John, zip:12345", "Search iPhone and add to cart"):
     - Break every interaction down into its atomic individual step.
     - Look for trigger buttons (e.g. Login, Search, Submit, Checkout) and generate CLICK steps for them.
     - Generate an INPUT step for each specific field provided.
     - Add assertion steps for expected results.
4. Target names should be descriptive identifiers matching what appears on screen (e.g. "Login_Button", "User_Id", "Password", "Submit_Button", "Search_Input", "Add_To_Cart").

EXPECTED OUTPUT FORMAT:
{
  "status": "success",
  "targetUrl": "https://example.com",
  "featureName": "FeatureName",
  "moduleName": "module_name",
  "testModel": [
    { "step": 1, "action": "NAVIGATE", "target": "URL", "value": "https://example.com" },
    { "step": 2, "action": "CLICK", "target": "Login_Button" },
    { "step": 3, "action": "INPUT", "target": "Username", "value": "admin" },
    { "step": 4, "action": "INPUT", "target": "Password", "value": "secret" },
    { "step": 5, "action": "CLICK", "target": "Submit_Button" },
    { "step": 6, "action": "ASSERT_VISIBLE", "target": "Dashboard" }
  ]
}
"""

def clean_url(url_str: str) -> str:
    if not url_str:
        return ""
    return url_str.strip().strip('"\'`()[]{}<>').rstrip('.,;')

def parse_test_intent(intent: str, config: dict = None) -> dict:
    """
    Universally transforms any test description into structured steps using AI.
    """
    if not intent or not intent.strip():
        return {"status": "error", "message": "Test prompt cannot be empty."}

    # Extract target URL
    extracted_url = ""
    url_match = re.search(r'https?://[^\s,\"\'>\)]+', intent)
    if url_match:
        extracted_url = clean_url(url_match.group(0))

    prompt = f"CONVERT THIS NATURAL LANGUAGE TEST INTENT INTO STRUCTURED TEST MODEL JSON:\n\n{intent.strip()}"

    try:
        raw_output = generate_text(prompt, system_prompt=SYSTEM_PROMPT, config=config, is_json=True)
        cleaned = clean_json_response(raw_output)
        parsed = json.loads(cleaned)

        if isinstance(parsed, dict) and "testModel" in parsed and len(parsed["testModel"]) > 0:
            for step in parsed.get("testModel", []):
                if step.get("action") == "NAVIGATE" and step.get("value"):
                    step["value"] = clean_url(step["value"])

            if not parsed.get("targetUrl"):
                parsed["targetUrl"] = extracted_url
            else:
                parsed["targetUrl"] = clean_url(parsed["targetUrl"])

            return parsed
    except Exception as e:
        pass

    # Universal Heuristic Fallback if LLM is unavailable
    return _universal_fallback_parse(intent, extracted_url)

def _universal_fallback_parse(intent: str, extracted_url: str = "") -> dict:
    steps = []
    step_num = 1
    target_url = extracted_url or "https://example.com"

    steps.append({"step": step_num, "action": "NAVIGATE", "target": "URL", "value": target_url})
    step_num += 1

    cleaned_intent = re.sub(r'^\s*\d+[\.\)]\s*', '\n', intent, flags=re.MULTILINE)
    segments = [seg.strip() for seg in re.split(r'[\n;]+', cleaned_intent) if seg.strip()]

    for segment in segments:
        seg_lower = segment.lower()
        if ('navigate' in seg_lower or 'goto' in seg_lower or 'open' in seg_lower) and ('http' in seg_lower or 'www' in seg_lower):
            continue

        # Key:Value pair detection (e.g. Field:Value, ID:Value)
        # Exclude URL protocols (e.g. https://) from KV pair detection
        kv_pairs = re.findall(r'([a-zA-Z0-9_\s]+)\s*[:=]\s*(?!\s*/\s*/)([^\s,;]+)', segment)
        if kv_pairs:
            if 'login' in seg_lower or 'sign' in seg_lower:
                steps.append({"step": step_num, "action": "CLICK", "target": "Login_Button"})
                step_num += 1

            for raw_k, raw_v in kv_pairs:
                clean_k = re.sub(r'^(?:login\s+with|fill\s+with|enter\s+the|enter|with)\s+', '', raw_k.strip(), flags=re.IGNORECASE)
                target_name = re.sub(r'[^a-zA-Z0-9_]', '_', clean_k.strip()).strip('_') or "InputField"
                steps.append({"step": step_num, "action": "INPUT", "target": target_name, "value": raw_v.strip().strip('"\'')})
                step_num += 1

            if 'login' in seg_lower:
                steps.append({"step": step_num, "action": "CLICK", "target": "Submit_Button"})
                step_num += 1
                steps.append({"step": step_num, "action": "ASSERT_VISIBLE", "target": "Dashboard"})
                step_num += 1
            continue

        # Standard Actions
        if any(w in seg_lower for w in ('type', 'enter', 'input', 'fill')):
            val_match = re.search(r"['\"]([^'\"]+)['\"]", segment) or re.search(r"(?:as|with|value)\s+([^\s,]+)", segment)
            val = val_match.group(1) if val_match else "test_data"
            t_match = re.search(r"(?:enter|type|input|fill)\s+(?:the\s+)?([a-zA-Z0-9_\s]+?)(?:\s+as|\s+with|\s+to|\s*['\"]|$)", segment, re.IGNORECASE)
            t_name = re.sub(r'[^a-zA-Z0-9_]', '_', t_match.group(1).strip() if t_match else "InputField").strip('_')
            steps.append({"step": step_num, "action": "INPUT", "target": t_name or "InputField", "value": val})
            step_num += 1
        elif any(w in seg_lower for w in ('click', 'press', 'tap', 'select')):
            t_match = re.search(r"(?:click|press|tap|select)\s+(?:on\s+)?(?:the\s+)?([a-zA-Z0-9_\s]+)", segment, re.IGNORECASE)
            t_name = re.sub(r'[^a-zA-Z0-9_]', '_', t_match.group(1).strip() if t_match else "Button").strip('_')
            steps.append({"step": step_num, "action": "CLICK", "target": t_name or "Button"})
            step_num += 1
        elif any(w in seg_lower for w in ('verify', 'assert', 'check', 'validate')):
            text_match = re.search(r"(?:text|contains)\s+['\"]([^'\"]+)['\"]", segment)
            if text_match:
                steps.append({"step": step_num, "action": "ASSERT_TEXT", "target": "Page_Element", "value": text_match.group(1)})
            else:
                t_match = re.search(r"(?:verify|assert|check)\s+(?:that\s+)?(?:the\s+)?([a-zA-Z0-9_\s]+)", segment, re.IGNORECASE)
                t_name = re.sub(r'[^a-zA-Z0-9_]', '_', t_match.group(1).strip() if t_match else "Target_Element").strip('_')
                steps.append({"step": step_num, "action": "ASSERT_VISIBLE", "target": t_name or "Target_Element"})
            step_num += 1

    return {
        "status": "success",
        "targetUrl": target_url,
        "featureName": "AutomatedTest",
        "moduleName": "test_scenario",
        "testModel": steps
    }
