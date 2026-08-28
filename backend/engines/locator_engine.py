import os
import re
import json
import logging
from ai_gateway import generate_text, clean_json_response

logger = logging.getLogger(__name__)

LOCATOR_AI_PROMPT = """You are an expert DOM & Locator Selector Engine for Playwright & Selenium.
Given an action target and a list of DOM candidate elements from the real web page, identify the most stable, unique and reliable selector (preferring clean XPath or standard CSS).

CRITICAL GUIDELINES:
1. Return ONLY valid JSON:
{
  "primary": "//input[@id='adminuserId']",
  "fallback": "input[name='userId']",
  "strategy": "XPATH_ID",
  "confidence": "HIGH"
}
2. Prefer unique ID, name, test-id, data-test, aria-label, or distinct text attributes over brittle positional XPaths.
3. For modals, dialogs, and floating elements: use role-based selectors with aria-label or accessible name.
4. For tabs and collapsible sections: include parent container context in the selector.
5. For iframes: use frame locator pattern: "iframe >> css=selector" or "iframe[name='name'] >> xpath=selector".
6. For dynamic elements (dropdowns, accordions): wait for state change, then use the specific input/button that appears.
7. NEVER use generic div/span with positional indices. Always qualify with meaningful attributes.
8. Handle hidden elements: use "//button[normalize-space()='Login']" for text-only buttons, not //div[@id='login'].
9. Distinguish between input fields and buttons: inputs need @type or @name, buttons need text content or @value.
10. For elements with similar names in different contexts: include parent container attribute (form, section, div[@role]).

CRITICAL RULES FOR INPUT/TYPE ACTIONS:
- When ACTION is "INPUT" or "TYPE": The selector MUST target an <input> element (or <textarea>/<select>), NEVER a label, span, div, or text node.
- For "User ID" / "Username" / "Institution ID" inputs: Find input[@type='text'] or input[not(@type)] with @name/@id containing "user", "inst", "cust", "login", "email" (case-insensitive partial match).
- For "Password" inputs: Find input[@type='password'] with @name/@id containing "pass", "pwd" (case-insensitive partial match).
- NEVER return selectors like "//*[text()='Password']" or "//label[text()='Password']" for INPUT actions - these are labels, not input fields.
- Use translate() for case-insensitive matching: contains(translate(@name, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'userid')
- For inputs, prefer @id > @name > @placeholder > @aria-label in that order.

EXAMPLE PATTERNS:
- Login button in modal: "//div[@role='dialog']//button[normalize-space()='Login']"
- Input in specific form: "form#login-form input[name='email']"
- Tab-triggered element: "//div[@tabindex='0'][normalize-space()='Settings']//input[@name='timeout']"
- Button in iframe: "iframe[name='payment-frame'] >> button:has-text('Pay Now')"
- CORRECT Password input: "//input[@type='password' and contains(translate(@name, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'pass')]"
- WRONG Password (label): "//div[contains(@class,'modal')]//*[text()='Password']"
"""

def resolve_locators(test_model: list, target_url: str, config: dict = None, live_browser: bool = True) -> dict:
    """
    Resolves locators for each step in test_model.
    Uses live Playwright headless browser if available and enabled; falls back gracefully to AI heuristics.
    """
    locator_map = {}

    if live_browser and target_url and target_url.startswith("http"):
        try:
            locator_map = _resolve_via_live_playwright(test_model, target_url, config)
            if locator_map:
                return locator_map
        except Exception as e:
            logger.warning(f"[LocatorEngine] Live Playwright resolution encountered an error: {e}. Falling back to AI heuristic resolution.")

    # Fallback to AI-based semantic selector generation
    return _resolve_via_ai_heuristics(test_model, target_url, config)

def _resolve_via_live_playwright(test_model: list, target_url: str, config: dict = None) -> dict:
    """Uses Playwright Python to inspect live DOM and execute steps sequentially with context-aware resolution."""
    from playwright.sync_api import sync_playwright

    locator_map = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            ignore_https_errors=True,
            viewport={"width": 1280, "height": 800}
        )
        page = context.new_page()

        try:
            page.goto(target_url, wait_until="load", timeout=25000)
            page.wait_for_timeout(2000)  # Wait for animations and dynamic content
        except Exception as e:
            logger.warning(f"Could not load initial URL {target_url}: {e}")

        for step in test_model:
            action = (step.get("action") or "").upper()
            target = step.get("target") or ""
            val = step.get("value") or ""

            if action == "NAVIGATE":
                if val and val != target_url:
                    try:
                        page.goto(val, wait_until="load", timeout=25000)
                        page.wait_for_timeout(2000)
                    except Exception:
                        pass
                continue

            if not target or target.upper() == "URL":
                continue

            # Use enhanced contextual resolution
            working_locator, confidence = _resolve_with_context(page, target, action)

            if not working_locator:
                # Fallback to AI-based resolution with fresh DOM snapshot
                candidates = _extract_dom_candidates_with_context(page)
                working_locator, confidence = _ai_resolve(page, target, action, candidates, config)

            # Generate robust fallback
            clean_key = re.sub(r'[^a-zA-Z0-9_]', '_', target).strip('_')
            fallback_loc = _generate_fallback_selector(target, action)

            locator_map[target] = {
                "key": clean_key,
                "primary": working_locator or _generate_default_xpath(target, action),
                "fallback": fallback_loc,
                "confidence": confidence,
                "action": action
            }

            # Advance the page state to enable next step DOM discovery
            _execute_step_safely(page, action, locator_map[target]["primary"], val)

        browser.close()

    return locator_map

def _resolve_with_context(page, target: str, action: str):
    """Resolve locator using enhanced context-aware heuristics."""
    clean = re.sub(r'[^a-zA-Z0-9]', '', target).lower()

    # Priority 1: Try element-specific with proper context
    specific_candidates = [
        # Prefer role-based context
        f"//*[role='dialog']//*[contains(translate(@name, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean}') or contains(translate(@id, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean}')]",
        f"//div[contains(@class,'modal')]//*[contains(translate(@name, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean}') or contains(translate(@id, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean}')]",
        f"//div[contains(@class,'form')]//*[contains(translate(@name, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean}') or contains(translate(@id, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean}')]",
        f"//*[role='dialog']//*[contains(text(), '{target}') and (name()='input' or name()='button' or name()='a')]",
        f"//div[contains(@class,'modal')]//*[contains(text(), '{target}') and (name()='input' or name()='button' or name()='a')]",

        # Action-specific patterns - case insensitive matching
        f"//button[contains(translate(normalize-space(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean}')]",
        f"//input[contains(translate(@value, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean}')]",
        f"//input[contains(translate(@placeholder, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean}')]",
        f"//input[contains(translate(@aria-label, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean}')]",
        f"//input[contains(translate(@name, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean}')]",
        f"//input[contains(translate(@id, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean}')]",
        f"//a[contains(translate(normalize-space(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean}')]",

        # ARIA-based selectors for accessibility
        f"//*[contains(translate(@aria-label, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean}')]",
        f"//*[contains(translate(@aria-labelledby, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean}')]",
        f"//button[@role='button'][contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean}')]",
    ]

    for sel in specific_candidates:
        try:
            loc = page.locator(sel).first
            if loc.is_visible(timeout=1000) or loc.count() > 0:
                # Verify the element is functional (enabled, clickable, etc.)
                if action == "CLICK":
                    if loc.is_enabled(timeout=500):
                        return sel, "CONTEXTUAL_VALIDATED"
                elif action in ("INPUT", "TYPE"):
                    if loc.get_attribute("type") in ("text", "email", "password", None):
                        return sel, "CONTEXTUAL_VALIDATED"
                else:
                    return sel, "CONTEXTUAL_VALIDATED"
        except Exception:
            continue

    return None, "LOW"

def _ai_resolve(page, target: str, action: str, candidates: list, config: dict = None):
    """Use AI to resolve locators from DOM candidates with better context."""
    if not candidates:
        return None, "LOW"

    try:
        # Get fresh DOM snapshot with full context
        dom_snapshot = _build_enhanced_dom_snapshot(page, candidates)

        prompt = f"TARGET: '{target}'\nACTION: {action}\nDOM SNIPPET (with context):\n{dom_snapshot}"
        ai_res = generate_text(prompt, system_prompt=LOCATOR_AI_PROMPT, config=config, is_json=True)
        parsed_ai = json.loads(clean_json_response(ai_res))
        primary_candidate = parsed_ai.get("primary")

        if primary_candidate:
            try:
                loc = page.locator(primary_candidate).first
                if loc.count() > 0:
                    return primary_candidate, "AI_DOM_ENHANCED"
            except Exception:
                pass
    except Exception as e:
        logger.warning(f"AI resolution error for {target}: {e}")

    return None, "LOW"

def _build_enhanced_dom_snapshot(page, candidates: list, max_items: int = 50) -> str:
    """Build enhanced DOM snapshot with parent context and visibility state."""
    snapshot = []
    for item in candidates[:max_items]:
        parent_ctx = item.get("parentContext", {})
        parent_str = ""
        if parent_ctx:
            parent_str = f" [in {parent_ctx.get('parentId', '')} / {parent_ctx.get('parentRole', '')}]"

        attrs = item.get("attributes", {})
        attrs_str = " ".join([f'{k}="{v}"' for k, v in attrs.items() if v])

        snapshot.append(f"  <{item.get('tag', 'div')} {attrs_str}>{parent_str} {item.get('text', '')[:30]}</{item.get('tag', 'div')}>")

    return "\n".join(snapshot)

def _extract_dom_candidates_with_context(page) -> list:
    """Extract DOM candidates with full parent context and state information."""
    try:
        elements = page.evaluate("""() => {
            const items = document.querySelectorAll('input, button, a, select, textarea, [role="button"], [role="link"], [role="dialog"]');
            return Array.from(items).slice(0, 150).map(el => {
                const attrs = {};
                for (let a of el.attributes) {
                    if (['id', 'name', 'type', 'placeholder', 'aria-label', 'aria-labelledby',
                         'class', 'role', 'value', 'data-test', 'data-testid', 'tabindex'].includes(a.name)) {
                        attrs[a.name] = a.value;
                    }
                }

                // Get parent context
                const parent = el.parentElement;
                const parentAttrs = {};
                if (parent) {
                    if (parent.id) parentAttrs.parentId = parent.id;
                    if (parent.getAttribute('role')) parentAttrs.parentRole = parent.getAttribute('role');
                    if (parent.className) parentAttrs.parentClass = parent.className.substring(0, 100);
                    if (parent.getAttribute('aria-label')) parentAttrs.parentAriaLabel = parent.getAttribute('aria-label');
                    // Check if parent has specific context like modal, form, etc.
                    if (parent.closest('[role="dialog"], .modal, .popup')) {
                        parentAttrs.isModalChild = true;
                    }
                    if (parent.closest('form')) {
                        parentAttrs.parentFormId = parent.closest('form').id || '';
                    }
                }

                // Get visibility state
                const rect = el.getBoundingClientRect();

                return {
                    tag: el.tagName.toLowerCase(),
                    text: (el.innerText || '').substring(0, 60).trim(),
                    attributes: attrs,
                    parentContext: parentAttrs,
                    visibility: rect.width > 0 && rect.height > 0
                };
            }).filter(i => Object.keys(i.attributes).length > 0 || i.text.length > 0);
        }""")
        return elements
    except Exception:
        return []

def _execute_step_safely(page, action: str, selector: str, value: str):
    """Executes step to progress page state without crashing the locator scraper."""
    try:
        if action == "CLICK":
            loc = page.locator(selector).first
            if loc.is_visible(timeout=2000) and loc.is_enabled(timeout=500):
                loc.click(timeout=3000)
                page.wait_for_timeout(1500)  # Wait for animations and network
        elif action in ("INPUT", "TYPE"):
            loc = page.locator(selector).first
            if loc.is_visible(timeout=2000):
                loc.fill(value or "test_input", timeout=3000)
                page.wait_for_timeout(300)
        elif action == "SELECT":
            loc = page.locator(selector).first
            if loc.is_visible(timeout=2000):
                try:
                    loc.select_option(label=value, timeout=2000)
                except Exception:
                    pass
    except Exception:
        pass

def _resolve_via_ai_heuristics(test_model: list, target_url: str, config: dict = None) -> dict:
    """AI + Heuristics locator synthesis when live browser cannot connect."""
    locator_map = {}

    targets_to_query = []
    for step in test_model:
        action = (step.get("action") or "").upper()
        target = step.get("target") or ""
        if action == "NAVIGATE" or not target or target.upper() == "URL":
            continue
        targets_to_query.append({"target": target, "action": action, "value": step.get("value")})

    if not targets_to_query:
        return {}

    # Query LLM for realistic locators
    prompt = f"TARGET URL: {target_url}\nGENERATE LOCATORS FOR THESE TEST TARGETS:\n{json.dumps(targets_to_query, indent=2)}"

    try:
        raw_res = generate_text(prompt, system_prompt=LOCATOR_AI_PROMPT, config=config, is_json=True)
        parsed = json.loads(clean_json_response(raw_res))

        if isinstance(parsed, dict):
            for item in targets_to_query:
                t = item["target"]
                clean_key = re.sub(r'[^a-zA-Z0-9_]', '_', t).strip('_')

                # Try direct match in parsed results
                if t in parsed and isinstance(parsed[t], dict):
                    loc_info = parsed[t]
                    locator_map[t] = {
                        "key": clean_key,
                        "primary": loc_info.get("primary") or _generate_default_xpath(t, item["action"]),
                        "fallback": loc_info.get("fallback") or _generate_fallback_selector(t, item["action"]),
                        "confidence": "AI_SYNTHESIZED",
                        "action": item["action"]
                    }
                elif "primary" in parsed and len(targets_to_query) == 1:
                    locator_map[t] = {
                        "key": clean_key,
                        "primary": parsed.get("primary"),
                        "fallback": parsed.get("fallback") or _generate_fallback_selector(t, item["action"]),
                        "confidence": "AI_SYNTHESIZED",
                        "action": item["action"]
                    }
    except Exception as e:
        logger.warning(f"AI Heuristic locator query failed: {e}")

    # Fill any remaining steps with context-aware defaults
    for item in targets_to_query:
        t = item["target"]
        if t not in locator_map:
            clean_key = re.sub(r'[^a-zA-Z0-9_]', '_', t).strip('_')
            locator_map[t] = {
                "key": clean_key,
                "primary": _generate_default_xpath(t, item["action"]),
                "fallback": _generate_fallback_selector(t, item["action"]),
                "confidence": "HEURISTIC_DEFAULT",
                "action": item["action"]
            }

    return locator_map

def _generate_fallback_selector(target: str, action: str) -> str:
    """Generate robust fallback selectors with proper escaping."""
    clean = re.sub(r'[^a-zA-Z0-9]', '', target)
    clean_key = re.sub(r'[^a-zA-Z0-9_]', '_', target).strip('_')

    if action == "CLICK":
        return f'//button[normalize-space()="{target}"], //a[normalize-space()="{target}"], //*[text()="{target}"]'
    elif action in ("INPUT", "TYPE"):
        t_lower = target.lower()
        # User ID / Institution ID / Username patterns
        if any(k in t_lower for k in ["user", "id", "username", "inst", "cust", "account"]):
            return f'//input[@type="text"][contains(translate(@name, "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"), "user") or contains(translate(@id, "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"), "user") or contains(translate(@name, "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"), "inst") or contains(translate(@id, "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"), "_inst")], //input[@name="{clean_key}"], //input[@id="{clean_key}"]'
        if "email" in t_lower:
            return f'//input[@type="email"][@name*="{clean_key}"], //input[@type="email"][@id="{clean}"]'
        if "password" in t_lower:
            # CRITICAL: Password MUST target input[type="password"], NEVER label text
            return f'//input[@type="password"][contains(translate(@name, "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"), "pass") or contains(translate(@id, "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"), "pass") or @name="{clean_key}" or @id="{clean_key}"]'
        # Generic input field - search for text/password inputs with relevant attributes
        return f'//input[@type="text"][contains(translate(@name, "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"), "{clean_key[:6].lower()}")], //input[@type="password"][contains(translate(@name, "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"), "{clean_key[:6].lower()}")]'
    elif action == "SELECT":
        return f'//select[@name*="{clean_key}"], //select[@id="{clean}"]'
    else:
        return f'//*[text()="{target}"], //span[normalize-space()="{target}"]'

def _generate_default_xpath(target: str, action: str) -> str:
    """Generates standard XPath based on action and target name convention with improved patterns."""
    t_lower = target.lower()
    clean = re.sub(r'[^a-zA-Z0-9]', '', target)

    # Handle login-related elements with proper context scoping
    if "login" in t_lower:
        if action == "CLICK":
            return f"//button[normalize-space()='{target}'], //input[@value='{target}'], //a[normalize-space()='{target}']"
        else:
            return f"//input[@name='{clean}'], //input[@id='{clean}'], //input[@placeholder*='login']"

    # Handle submit elements
    if "submit" in t_lower and action == "CLICK":
        return f"//input[@type='submit'][@value='{target}'], //button[@type='submit'][normalize-space()='{target}']"

    # Handle logout
    if "logout" in t_lower and action == "CLICK":
        return f"//a[normalize-space()='{target}'], //button[normalize-space()='{target}'], //li/a[normalize-space()='{target}']"

    # Determine element type based on action
    if action in ("CLICK", "BUTTON"):
        return f"//*[text()='{target}' or normalize-space(text())='{target}'], //button[normalize-space()='{target}'], //a[normalize-space()='{target}'], //input[@value='{target}']"

    if action in ("INPUT", "TYPE"):
        # User ID / Institution ID / Username - prioritize text input fields
        if any(k in t_lower for k in ["user", "id", "username", "inst", "cust", "account", "institution"]):
            return f"//input[@type='text'][contains(translate(@name, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean.lower()}') or contains(translate(@id, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean.lower()}') or contains(translate(@name, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'user') or contains(translate(@id, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'user')], //input[contains(translate(@name, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean.lower()}')]"

        if "email" in t_lower:
            return f"//input[@type='email'][@name*='{clean[:6]}'], //input[@id*='{clean[:6]}'], //input[@placeholder*='email']"

        if any(k in t_lower for k in ["password", "pass"]):
            # CRITICAL: Password MUST target input[type="password"], NEVER label text
            return f"//input[@type='password'][contains(translate(@name, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnoprstuvwxyz'), '{clean.lower()}') or contains(translate(@id, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{clean.lower()}')]"

        # Generic input field
        return f"//input[@name*='{clean[:8]}'], //input[@id*='{clean[:8]}']"

    if action == "SELECT":
        return f"//select[@name*='{clean[:8]}'], //select[@id*='{clean[:8]}']"

    if action == "ASSERT_VISIBLE":
        return f"//{target}[text()='{target}' or @id='{clean}' or @name='{clean}']"

    # Default fallback - be more specific with normalize-space
    return f"//*[normalize-space(text())='{target}'], //span[normalize-space()='{target}'], text()='{target}'"