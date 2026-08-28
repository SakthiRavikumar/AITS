import re
import csv
import io


def generate_pyplaywright_bundle(test_model: list, locator_map: dict, base_name: str = "login", feature_name: str = None, test_data: dict = None) -> dict:
    """
    Generates PyPlaywright framework files matching the repository POM structure:
    1. Locators file: locators/<module>_locators.py
    2. Page Object file: pages/<module>/<module>_page.py
    3. Test file: tests/ui/test_<module>.py
    4. Standalone self-contained script
    5. CSV Utility: src/utils/csv_util.py
    6. Datasheet: src/data/Datasheet.csv
    """
    if test_data is None:
        test_data = {}
    # Clean naming
    clean_base = re.sub(r'[^a-zA-Z0-9_]', '_', base_name).strip('_').lower() or "custom_test"
    class_prefix = "".join(part.capitalize() for part in clean_base.split('_')) or "CustomTest"
    feature_title = feature_name or class_prefix

    # 1. Generate Locators Code
    locators_code = _generate_locators_file(locator_map, class_prefix)

    # 2. Generate Page Object Code
    page_code = _generate_page_file(test_model, locator_map, clean_base, class_prefix)

    # 3. Generate Pytest Test Code (data-driven if test_data provided)
    if test_data:
        test_code = _generate_test_file_data_driven(test_model, clean_base, class_prefix, feature_title, test_data)
    else:
        test_code = _generate_test_file(test_model, clean_base, class_prefix, feature_title)

    # 4. Generate Standalone Executable Test File
    standalone_code = _generate_standalone_file(test_model, locator_map, clean_base, class_prefix, feature_title)

    # 5. Generate CSV Utility
    csv_util_code = _generate_csv_util_file()

    # 6. Generate Datasheet CSV
    datasheet_csv = _generate_datasheet_file(test_data)

    return {
        "moduleName": clean_base,
        "classPrefix": class_prefix,
        "files": {
            "locators": {
                "fileName": f"{clean_base}_locators.py",
                "relativePath": f"src/locators/{clean_base}_locators.py",
                "code": locators_code
            },
            "pageObject": {
                "fileName": f"{clean_base}_page.py",
                "relativePath": f"src/pages/{clean_base}/{clean_base}_page.py",
                "code": page_code
            },
            "testFile": {
                "fileName": f"test_{clean_base}.py",
                "relativePath": f"src/tests/ui/test_{clean_base}.py",
                "code": test_code
            },
            "standalone": {
                "fileName": f"standalone_test_{clean_base}.py",
                "relativePath": f"standalone_test_{clean_base}.py",
                "code": standalone_code
            },
            "csvUtil": {
                "fileName": "csv_util.py",
                "relativePath": f"src/utils/csv_util.py",
                "code": csv_util_code
            },
            "datasheet": {
                "fileName": "Datasheet.csv",
                "relativePath": f"src/data/Datasheet.csv",
                "code": datasheet_csv
            }
        }
    }


def _generate_locators_file(locator_map: dict, class_prefix: str) -> str:
    lines = [
        f"class {class_prefix}Locators:",
        '    """Locator definitions for ' + class_prefix + ' Page Object Model"""'
    ]

    if not locator_map:
        lines.append("    # No dynamic locators were mapped")
        lines.append('    Default_Element = "//body"')
        return "\n".join(lines) + "\n"

    for target, info in locator_map.items():
        key = info.get("key") or re.sub(r'[^a-zA-Z0-9_]', '_', target).strip('_')
        primary_sel = info.get("primary") or f"text={target}"
        # Escape quotes if needed
        primary_sel_escaped = primary_sel.replace('"', '\\"')
        lines.append(f'    {key} = "{primary_sel_escaped}"')

    return "\n".join(lines) + "\n"


def _generate_csv_util_file() -> str:
    """Generates a CSV utility module for reading test data."""
    lines = [
        "import csv",
        "import os",
        "",
        "class CSVUtil:",
        "    @staticmethod",
        "    def get_sheet(file_name: str, sheet_name: str = None) -> list[dict[str, str]]:",
        "        \"\"\"",
        "        Reads a CSV file and returns data as a list of dictionaries.",
        "        Each row is represented as a dict with column headers as keys.",
        "        ",
        "        :param file_name: CSV file name (without extension, expects .csv)",
        "        :param sheet_name: Not used for CSV, kept for compatibility",
        "        :return: List of dicts [{header:value}, ...]",
        "        \"\"\"",
        "        data = []",
        "        # Assuming CSV file is located in src/data directory relative to project root",
        "        # Adjust path as needed",
        "        file_path = os.path.join(os.path.dirname(__file__), '..', 'data', f\"{file_name}.csv\")",
        "        ",
        "        try:",
        "            with open(file_path, mode='r', encoding='utf-8') as csvfile:",
        "                reader = csv.DictReader(csvfile)",
        "                for row in reader:",
        "                    # Convert all values to string, handle None",
        "                    row_dict = {k: ('' if v is None else str(v)) for k, v in row.items()}",
        "                    data.append(row_dict)",
        "        except FileNotFoundError:",
        "            print(f\"[CSVUtil] File not found: {file_path}\")",
        "        except Exception as e:",
        "            print(f\"[CSVUtil] Error reading CSV file: {e}\")",
        "        ",
        "        return data",
    ]
    return "\n".join(lines) + "\n"


def _generate_datasheet_file(test_data: dict[str, str]) -> str:
    """Generates CSV content for the datasheet based on extracted test data."""
    if not test_data:
        # Return empty CSV with just headers if no data
        return ""
    output = io.StringIO()
    writer = csv.writer(output)
    # Write header
    writer.writerow(test_data.keys())
    # Write row
    writer.writerow(test_data.values())
    return output.getvalue()


def _generate_page_file(test_model: list, locator_map: dict, module_name: str, class_prefix: str) -> str:
    lines = [
        "import allure",
        "from playwright.sync_api import Page",
        "from pages.base_page import BasePage",
        f"from locators.{module_name}_locators import {class_prefix}Locators",
        "",
        "",
        f"class {class_prefix}Page(BasePage):",
        "    def __init__(self, page: Page):",
        "        super().__init__(page)",
        ""
    ]

    generated_methods = set()

    for step in test_model:
        action = (step.get("action") or "").upper()
        target = step.get("target") or ""
        val = step.get("value") or ""

        if action == "NAVIGATE":
            method_name = "navigate_to_app"
            if method_name not in generated_methods:
                generated_methods.add(method_name)
                lines.extend([
                    '    @allure.step("Navigate to application")',
                    f'    def {method_name}(self, url: str):',
                    "        self.navigate(url)",
                    ""
                ])

        elif action == "CLICK":
            loc_key = locator_map.get(target, {}).get("key") or re.sub(r'[^a-zA-Z0-9_]', '_', target).strip('_')
            method_name = f"click_{loc_key.lower()}"
            if method_name not in generated_methods:
                generated_methods.add(method_name)
                lines.extend([
                    f'    @allure.step("Click {target}")',
                    f'    def {method_name}(self):',
                    f'        self.click_by_locator({class_prefix}Locators.{loc_key}, description="{target}")',
                    ""
                ])

        elif action in ("INPUT", "TYPE"):
            loc_key = locator_map.get(target, {}).get("key") or re.sub(r'[^a-zA-Z0-9_]', '_', target).strip('_')
            param_name = loc_key.lower()
            method_name = f"enter_{loc_key.lower()}"
            if method_name not in generated_methods:
                generated_methods.add(method_name)
                lines.extend([
                    f'    @allure.step("Enter {target}")',
                    f'    def {method_name}(self, {param_name}: str):',
                    f'        self.fill({class_prefix}Locators.{loc_key}, {param_name}, description="{target}")',
                    ""
                ])

        elif action == "SELECT":
            loc_key = locator_map.get(target, {}).get("key") or re.sub(r'[^a-zA-Z0-9_]', '_', target).strip('_')
            method_name = f"select_{loc_key.lower()}"
            if method_name not in generated_methods:
                generated_methods.add(method_name)
                lines.extend([
                    f'    @allure.step("Select {target}")',
                    f'    def {method_name}(self, option: str = "{val}"):',
                    f'        self.select_option_custom({class_prefix}Locators.{loc_key}, option=option, description="{target}")',
                    ""
                ])

        elif action == "ASSERT_VISIBLE":
            loc_key = locator_map.get(target, {}).get("key") or re.sub(r'[^a-zA-Z0-9_]', '_', target).strip('_')
            method_name = f"verify_{loc_key.lower()}_visible"
            if method_name not in generated_methods:
                generated_methods.add(method_name)
                lines.extend([
                    f'    @allure.step("Verify {target} is visible")',
                    f'    def {method_name}(self):',
                    f'        self.assert_visible({class_prefix}Locators.{loc_key}, description="{target}")',
                    ""
                ])

        elif action == "ASSERT_TEXT":
            loc_key = locator_map.get(target, {}).get("key") or re.sub(r'[^a-zA-Z0-9_]', '_', target).strip('_')
            method_name = f"verify_{loc_key.lower()}_text"
            if method_name not in generated_methods:
                generated_methods.add(method_name)
                lines.extend([
                    f'    @allure.step("Verify {target} contains expected text")',
                    f'    def {method_name}(self, expected_text: str = "{val}"):',
                    f'        locator = self.page.locator({class_prefix}Locators.{loc_key})',
                    f'        self.assert_text_contains(locator, expected_text, description="{target}")',
                    ""
                ])

        elif action == "SCREENSHOT":
            method_name = "capture_snapshot"
            if method_name not in generated_methods:
                generated_methods.add(method_name)
                lines.extend([
                    f'    @allure.step("Capture screenshot")',
                    f'    def {method_name}(self, name: str = "{target}"):',
                    f'        self.attach_screenshot(name)',
                    ""
                ])

    return "\n".join(lines) + "\n"


def _generate_test_file(test_model: list, module_name: str, class_prefix: str, feature_title: str) -> str:
    lines = [
        "import pytest",
        "import allure",
        f"from pages.{module_name}.{module_name}_page import {class_prefix}Page",
        "",
        "",
        f"class Test{class_prefix}:",
        "    @pytest.mark.regression_sanity",
        "    @pytest.mark.sanity",
        f'    @allure.feature("{feature_title}")',
        f"    def test_{module_name}_flow(self, page):",
        f"        app = {class_prefix}Page(page)",
        ""
    ]

    target_url = "https://example.com"
    for step in test_model:
        if step.get("action") == "NAVIGATE" and step.get("value"):
            target_url = step.get("value")
            break

    # Build sequence of calls
    for step in test_model:
        action = (step.get("action") or "").upper()
        target = step.get("target") or ""
        val = step.get("value") or ""
        loc_key = re.sub(r'[^a-zA-Z0-9_]', '_', target).strip('_').lower()

        if action == "NAVIGATE":
            lines.append(f'        app.navigate_to_app("{val or target_url}")')
        elif action == "CLICK":
            lines.append(f'        app.click_{loc_key}()')
        elif action in ("INPUT", "TYPE"):
            lines.append(f'        app.enter_{loc_key}("{val}")')
        elif action == "SELECT":
            lines.append(f'        app.select_{loc_key}("{val}")')
        elif action == "ASSERT_VISIBLE":
            lines.append(f'        app.verify_{loc_key}_visible()')
        elif action == "ASSERT_TEXT":
            lines.append(f'        app.verify_{loc_key}_text("{val}")')
        elif action == "SCREENSHOT":
            lines.append(f'        app.capture_snapshot("{target}")')
        elif action == "WAIT":
            secs = val if val and val.isdigit() else 2
            lines.append(f'        app.pause({secs})')

    return "\n".join(lines) + "\n"


def _generate_test_file_data_driven(test_model: list, module_name: str, class_prefix: str, feature_title: str, test_data: dict[str, str]) -> str:
    lines = [
        "import pytest",
        "import allure",
        f"from pages.{module_name}.{module_name}_page import {class_prefix}Page",
        "from utils.csv_util import CSVUtil",
        "",
        "",
        f"class Test{class_prefix}:",
        "    # Load test data from CSV",
        f"    test_data = CSVUtil.get_sheet(\"Datasheet\")",
        "    ",
        "    @pytest.mark.regression_sanity",
        "    @pytest.mark.sanity",
        f'    @allure.feature("{feature_title}")',
        f"    @pytest.mark.parametrize(\"data\", test_data)",
        f"    def test_{module_name}_flow(self, page, data):",
        f"        app = {class_prefix}Page(page)",
        ""
    ]

    target_url = "https://example.com"
    for step in test_model:
        if step.get("action") == "NAVIGATE" and step.get("value"):
            target_url = step.get("value")
            break

    # Build sequence of calls, replacing hardcoded values with data[field]
    for step in test_model:
        action = (step.get("action") or "").upper()
        target = step.get("target") or ""
        val = step.get("value") or ""
        loc_key = re.sub(r'[^a-zA-Z0-9_]', '_', target).strip('_').lower()

        if action == "NAVIGATE":
            lines.append(f'        app.navigate_to_app(data["url"])')
        elif action == "CLICK":
            lines.append(f'        app.click_{loc_key}()')
        elif action in ("INPUT", "TYPE"):
            # Use data[loc_key] for the value
            lines.append(f'        app.enter_{loc_key}(data["{loc_key}"])')
        elif action == "SELECT":
            lines.append(f'        app.select_{loc_key}(data["{loc_key}"])')
        elif action == "ASSERT_VISIBLE":
            lines.append(f'        app.verify_{loc_key}_visible()')
        elif action == "ASSERT_TEXT":
            lines.append(f'        app.verify_{loc_key}_text(data["{loc_key}"])')
        elif action == "SCREENSHOT":
            lines.append(f'        app.capture_snapshot("{target}")')
        elif action == "WAIT":
            secs = val if val and val.isdigit() else 2
            lines.append(f'        app.pause({secs})')

    return "\n".join(lines) + "\n"


def _generate_standalone_file(test_model: list, locator_map: dict, module_name: str, class_prefix: str, feature_title: str) -> str:
    """Generates a self-contained Playwright python test executable with pytest."""
    lines = [
        '"""',
        f'Standalone pytest Playwright script for: {feature_title}',
        'Run directly using: pytest standalone_test_' + module_name + '.py --headed',
        '"""',
        "import pytest",
        "import allure",
        "from playwright.sync_api import Page, expect",
        "",
        f"class Test{class_prefix}Standalone:",
        f'    @allure.feature("{feature_title}")',
        f"    def test_{module_name}(self, page: Page):",
        "        # Set timeout",
        "        page.set_default_timeout(20000)",
        ""
    ]

    for step in test_model:
        action = (step.get("action") or "").upper()
        target = step.get("target") or ""
        val = step.get("value") or ""
        loc_info = locator_map.get(target, {})
        selector = loc_info.get("primary") or f"text={target}"
        selector_escaped = selector.replace('"', '\\"')

        if action == "NAVIGATE":
            lines.append(f'        # Navigate')
            lines.append(f'        page.goto("{val}", wait_until="load")')
        elif action == "CLICK":
            lines.append(f'        # Click {target}')
            lines.append(f'        page.locator("{selector_escaped}").first.click()')
        elif action in ("INPUT", "TYPE"):
            lines.append(f'        # Enter {target}')
            lines.append(f'        page.locator("{selector_escaped}").first.fill("{val}")')
        elif action == "SELECT":
            lines.append(f'        # Select {target}')
            lines.append(f'        page.locator("{selector_escaped}").first.select_option(label="{val}")')
        elif action == "ASSERT_VISIBLE":
            lines.append(f'        # Assert {target} visible')
            lines.append(f'        expect(page.locator("{selector_escaped}").first).to_be_visible()')
        elif action == "ASSERT_TEXT":
            lines.append(f'        # Assert {target} contains text')
            lines.append(f'        expect(page.locator("{selector_escaped}").first).to_contain_text("{val}")')
        elif action == "SCREENSHOT":
            lines.append(f'        # Screenshot')
            lines.append(f'        allure.attach(page.screenshot(full_page=True), name="{target}", attachment_type=allure.attachment_type.PNG)')
        elif action == "WAIT":
            secs = int(val) if val and val.isdigit() else 2
            lines.append(f'        page.wait_for_timeout({secs * 1000})')

    return "\n".join(lines) + "\n"