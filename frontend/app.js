/**
 * AITS — AI Playwright Test Script Generator Frontend Controller
 */

document.addEventListener('DOMContentLoaded', () => {
  // Initialize Lucide icons
  lucide.createIcons();

  // --- DOM Elements ---
  const form = document.getElementById('generatorForm');
  const btnGenerate = document.getElementById('btnGenerate');
  const promptInput = document.getElementById('promptInput');
  const fileNameInput = document.getElementById('fileNameInput');
  const liveDomToggle = document.getElementById('liveDomToggle');
  const charCounter = document.getElementById('charCounter');
  const exampleSelector = document.getElementById('exampleSelector');

  const progressTracker = document.getElementById('progressTracker');
  const step1 = document.getElementById('step1');
  const step2 = document.getElementById('step2');
  const step3 = document.getElementById('step3');

  const emptyState = document.getElementById('emptyState');
  const codeContainers = document.getElementById('codeContainers');
  const tabsNav = document.getElementById('tabsNav');
  const tabButtons = document.querySelectorAll('.tab-btn');

  const tabLabelLocators = document.getElementById('tabLabelLocators');
  const tabLabelPageObject = document.getElementById('tabLabelPageObject');
  const tabLabelTestFile = document.getElementById('tabLabelTestFile');
  const tabLabelDatasheet = document.getElementById('tabLabelDatasheet');

  const pathLocators = document.getElementById('pathLocators');
  const pathPageObject = document.getElementById('pathPageObject');
  const pathTestFile = document.getElementById('pathTestFile');
  const pathStandalone = document.getElementById('pathStandalone');
  const pathDatasheet = document.getElementById('pathDatasheet');

  const codeLocators = document.getElementById('codeLocators');
  const codePageObject = document.getElementById('codePageObject');
  const codeTestFile = document.getElementById('codeTestFile');
  const codeStandalone = document.getElementById('codeStandalone');
  const codeJsonModel = document.getElementById('codeJsonModel');
  const codeDatasheet = document.getElementById('codeDatasheet');

  const btnCopyActive = document.getElementById('btnCopyActive');
  const btnCopyDatasheet = document.getElementById('btnCopyDatasheet');
  const btnDownloadZip = document.getElementById('btnDownloadZip');
  const toast = document.getElementById('toast');
  const toastMsg = document.getElementById('toastMsg');

  // Modal elements
  const btnSettingsModal = document.getElementById('btnSettingsModal');
  const settingsModal = document.getElementById('settingsModal');
  const btnCloseSettings = document.getElementById('btnCloseSettings');
  const btnSaveSettings = document.getElementById('btnSaveSettings');
  const btnResetSettings = document.getElementById('btnResetSettings');
  const aiProviderSelect = document.getElementById('aiProviderSelect');
  const apiKeyInput = document.getElementById('apiKeyInput');
  const modelNameInput = document.getElementById('modelNameInput');
  const baseUrlInput = document.getElementById('baseUrlInput');
  const baseUrlGroup = document.getElementById('baseUrlGroup');
  const apiKeyGroup = document.getElementById('apiKeyGroup');
  const providerTag = document.getElementById('providerTag');

  // State
  let generatedData = null;
  let activeTab = 'locators';

  // --- Example Scenario Templates ---
  const EXAMPLES = {
    login_basic: {
      fileName: 'login',
      prompt: `1. Navigate to https://the-internet.herokuapp.com/login
2. Enter User ID 'tomsmith'
3. Enter Password 'SuperSecretPassword!'
4. Click Submit button
5. Verify Home Page is visible and contains text 'Secure Area'
6. Capture snapshot 'dashboard_verified'`
    },
    ecommerce_checkout: {
      fileName: 'inventory_checkout',
      prompt: `1. Navigate to https://www.saucedemo.com/
2. Enter Username 'standard_user'
3. Enter Password 'secret_sauce'
4. Click Login button
5. Click Add to Cart button for 'Sauce Labs Backpack'
6. Click Shopping Cart link
7. Click Checkout button
8. Enter First Name 'John', Last Name 'Doe', and Postal Code '12345'
9. Click Continue button
10. Verify Checkout Overview page is visible`
    },
    banking_portal: {
      fileName: 'merchant_registration',
      prompt: `1. Navigate to https://oab-uat.bankportal.com/admin/login
2. Click Admin Login
3. Enter Admin User ID 'bank_admin_01' and Admin Password 'Password@2026'
4. Click Submit button
5. Verify Dashboard is visible
6. Click Merchant Management menu
7. Click Add New Merchant button
8. Enter Merchant Name 'Apex Global LLC' and Merchant Code 'MCH_9941'
9. Select Currency option 'USD'
10. Click Save Merchant button
11. Verify Success Alert text 'Merchant registered successfully'`
    }
  };

  // --- Settings Management (LocalStorage) ---
  const DEFAULT_CONFIG = {
    provider: 'GOOGLE',
    apiKey: '',
    model: 'gemini-2.5-flash',
    baseUrl: ''
  };

  function loadSettings() {
    try {
      const saved = localStorage.getItem('aits_ai_config');
      return saved ? JSON.parse(saved) : DEFAULT_CONFIG;
    } catch {
      return DEFAULT_CONFIG;
    }
  }

  function saveSettings(cfg) {
    localStorage.setItem('aits_ai_config', JSON.stringify(cfg));
    updateSettingsUI(cfg);
  }

  function updateSettingsUI(cfg) {
    aiProviderSelect.value = cfg.provider || 'GOOGLE';
    apiKeyInput.value = cfg.apiKey || '';
    modelNameInput.value = cfg.model || 'gemini-2.5-flash';
    baseUrlInput.value = cfg.baseUrl || '';

    providerTag.textContent = cfg.provider || 'Gemini';

    if (cfg.provider === 'OLLAMA') {
      baseUrlGroup.classList.remove('hidden');
      apiKeyGroup.classList.add('hidden');
      if (!modelNameInput.value || modelNameInput.value.includes('gemini')) {
        modelNameInput.value = 'llama3';
      }
    } else if (cfg.provider === 'CUSTOM' || cfg.provider === 'GROQ') {
      baseUrlGroup.classList.remove('hidden');
      apiKeyGroup.classList.remove('hidden');
      if (cfg.provider === 'GROQ' && !modelNameInput.value) {
        modelNameInput.value = 'llama-3.3-70b-versatile';
      }
    } else {
      baseUrlGroup.classList.add('hidden');
      apiKeyGroup.classList.remove('hidden');
    }
  }

  const currentConfig = loadSettings();
  updateSettingsUI(currentConfig);

  // Provider change event
  aiProviderSelect.addEventListener('change', () => {
    const val = aiProviderSelect.value;
    if (val === 'GOOGLE') {
      modelNameInput.value = 'gemini-2.5-flash';
      baseUrlGroup.classList.add('hidden');
      apiKeyGroup.classList.remove('hidden');
    } else if (val === 'OPENAI') {
      modelNameInput.value = 'gpt-4o-mini';
      baseUrlGroup.classList.add('hidden');
      apiKeyGroup.classList.remove('hidden');
    } else if (val === 'GROQ') {
      modelNameInput.value = 'llama-3.3-70b-versatile';
      baseUrlInput.value = 'https://api.groq.com/openai/v1';
      baseUrlGroup.classList.remove('hidden');
      apiKeyGroup.classList.remove('hidden');
    } else if (val === 'OLLAMA') {
      modelNameInput.value = 'llama3';
      baseUrlInput.value = 'http://localhost:11434';
      baseUrlGroup.classList.remove('hidden');
      apiKeyGroup.classList.add('hidden');
    } else {
      baseUrlGroup.classList.remove('hidden');
      apiKeyGroup.classList.remove('hidden');
    }
  });

  // Modal open/close
  btnSettingsModal.addEventListener('click', () => settingsModal.classList.remove('hidden'));
  btnCloseSettings.addEventListener('click', () => settingsModal.classList.add('hidden'));
  btnSaveSettings.addEventListener('click', () => {
    const newCfg = {
      provider: aiProviderSelect.value,
      apiKey: apiKeyInput.value.trim(),
      model: modelNameInput.value.trim(),
      baseUrl: baseUrlInput.value.trim()
    };
    saveSettings(newCfg);
    settingsModal.classList.add('hidden');
    showToast('AI Settings saved successfully!');
  });
  btnResetSettings.addEventListener('click', () => {
    saveSettings(DEFAULT_CONFIG);
    settingsModal.classList.add('hidden');
    showToast('Reset to default Gemini settings');
  });

  // Character Counter & Module Label live sync
  promptInput.addEventListener('input', () => {
    charCounter.textContent = `${promptInput.value.length} chars`;
  });

  fileNameInput.addEventListener('input', () => {
    const clean = fileNameInput.value.trim().toLowerCase().replace(/[^a-z0-9_]/g, '_') || 'login';
    tabLabelLocators.textContent = `${clean}_locators.py`;
    tabLabelPageObject.textContent = `${clean}_page.py`;
    tabLabelTestFile.textContent = `test_${clean}.py`;
    tabLabelDatasheet.textContent = `Datasheet`;

    pathLocators.textContent = `src/locators/${clean}_locators.py`;
    pathPageObject.textContent = `src/pages/${clean}/${clean}_page.py`;
    pathTestFile.textContent = `src/tests/ui/test_${clean}.py`;
    pathStandalone.textContent = `standalone_test_{clean}.py`;
    pathDatasheet.textContent = `src/data/Datasheet.csv`;
  });

  // Example Scenario Selector
  exampleSelector.addEventListener('change', (e) => {
    const key = e.target.value;
    if (EXAMPLES[key]) {
      fileNameInput.value = EXAMPLES[key].fileName;
      promptInput.value = EXAMPLES[key].prompt;
      fileNameInput.dispatchEvent(new Event('input'));
      promptInput.dispatchEvent(new Event('input'));
    }
  });

  // --- Generation Pipeline Execution ---
  form.addEventListener('submit', async (e) => {
    e.preventDefault();

    const intent = promptInput.value.trim();
    const fileName = fileNameInput.value.trim();
    const liveBrowser = liveDomToggle.checked;
    const aiConfig = loadSettings();

    if (!intent) {
      showToast('Please provide a test intent description.', true);
      return;
    }

    // Set UI loading state
    btnGenerate.disabled = true;
    btnGenerate.innerHTML = `<i data-lucide="loader-2" class="spin"></i> <span>Synthesizing Test Suite...</span>`;
    lucide.createIcons();

    progressTracker.classList.remove('hidden');
    setStepState(step1, 'active');
    setStepState(step2, 'pending');
    setStepState(step3, 'pending');

    try {
      // Simulate/Trigger stage progression
      setTimeout(() => {
        setStepState(step1, 'completed');
        setStepState(step2, 'active');
      }, 1000);

      const response = await fetch('/api/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          intent,
          fileName,
          liveBrowser,
          aiConfig
        })
      });

      const data = await response.json();

      if (!response.ok || data.status === 'error') {
        throw new Error(data.message || 'Generation failed.');
      }

      if (data.status === 'missing_dependencies') {
        const reasons = data.missingDependencies.map(d => `${d.parameter}: ${d.reason}`).join('\n');
        alert(`Clarifications Needed:\n\n${reasons}`);
        return;
      }

      setStepState(step2, 'completed');
      setStepState(step3, 'active');

      setTimeout(() => {
        setStepState(step3, 'completed');
      }, 400);

      generatedData = data;
      renderGeneratedFiles(data);
      showToast('PyPlaywright test suite synthesized successfully!');

    } catch (err) {
      console.error(err);
      showToast(err.message || 'Failed to synthesize test suite', true);
    } finally {
      btnGenerate.disabled = false;
      btnGenerate.innerHTML = `<i data-lucide="wand-2"></i> <span>Generate PyPlaywright Scripts</span>`;
      lucide.createIcons();
    }
  });

  function setStepState(stepEl, state) {
    stepEl.classList.remove('active', 'completed');
    const statusIcon = stepEl.querySelector('.step-status');

    if (state === 'active') {
      stepEl.classList.add('active');
      statusIcon.innerHTML = `<i data-lucide="loader-2" class="spin"></i>`;
    } else if (state === 'completed') {
      stepEl.classList.add('completed');
      statusIcon.innerHTML = `<i data-lucide="check-circle-2"></i>`;
    } else {
      statusIcon.innerHTML = `<i data-lucide="circle"></i>`;
    }
    lucide.createIcons();
  }

  function renderGeneratedFiles(data) {
    emptyState.classList.add('hidden');
    codeContainers.classList.remove('hidden');

    const files = data.bundle?.files || {};

    // Locators
    codeLocators.textContent = files.locators?.code || '# No locators generated';
    pathLocators.textContent = files.locators?.relativePath || 'src/locators/locators.py';

    // Page Object
    codePageObject.textContent = files.pageObject?.code || '# No page object generated';
    pathPageObject.textContent = files.pageObject?.relativePath || 'src/pages/page.py';

    // Test File
    codeTestFile.textContent = files.testFile?.code || '# No test file generated';
    pathTestFile.textContent = files.testFile?.relativePath || 'src/tests/ui/test.py';

    // Standalone
    codeStandalone.textContent = files.standalone?.code || '# No standalone script generated';
    pathStandalone.textContent = files.standalone?.relativePath || 'standalone_test.py';

    // JSON Model
    codeJsonModel.textContent = JSON.stringify({
      testModel: data.testModel,
      locatorMap: data.locatorMap
    }, null, 2);

    // Datasheet
    codeDatasheet.textContent = files.datasheet?.code || '# No datasheet generated';
    pathDatasheet.textContent = files.datasheet?.relativePath || 'src/data/Datasheet.csv';

    // Trigger syntax highlighting
    Prism.highlightAll();
  }

  // --- Tab Switching ---
  tabButtons.forEach(btn => {
    btn.addEventListener('click', () => {
      tabButtons.forEach(b => b.classList.remove('active'));
      document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));

      btn.classList.add('active');
      activeTab = btn.dataset.tab;
      document.getElementById(`tabContent_${activeTab}`).classList.add('active');
    });
  });

  // --- Copy to Clipboard (Active Tab) ---
  btnCopyActive.addEventListener('click', async () => {
    let textToCopy = '';
    if (activeTab === 'locators') textToCopy = codeLocators.textContent;
    else if (activeTab === 'pageObject') textToCopy = codePageObject.textContent;
    else if (activeTab === 'testFile') textToCopy = codeTestFile.textContent;
    else if (activeTab === 'standalone') textToCopy = codeStandalone.textContent;
    else if (activeTab === 'jsonModel') textToCopy = codeJsonModel.textContent;
    else if (activeTab === 'datasheet') textToCopy = codeDatasheet.textContent;

    if (!textToCopy) {
      showToast('No code to copy yet.', true);
      return;
    }

    try {
      await navigator.clipboard.writeText(textToCopy);
      showToast('Copied active file to clipboard!');
    } catch (e) {
      showToast('Failed to copy to clipboard', true);
    }
  });

  // --- Copy Datasheet (TSV) ---
  btnCopyDatasheet.addEventListener('click', async () => {
    const datasheetContent = codeDatasheet.textContent;
    if (!datasheetContent || datasheetContent === '# No datasheet generated') {
      showToast('No datasheet to copy yet.', true);
      return;
    }

    // Convert CSV to TSV: replace commas with tabs
    // We assume no commas inside values (simple key-value extraction)
    const tsvContent = datasheetContent.replace(/,/g, '\t');

    try {
      await navigator.clipboard.writeText(tsvContent);
      showToast('Copied datasheet to clipboard (TSV format)!');
    } catch (e) {
      showToast('Failed to copy datasheet to clipboard', true);
    }
  });

  // --- Download as ZIP ---
  btnDownloadZip.addEventListener('click', async () => {
    if (!generatedData?.bundle?.files) {
      showToast('Generate test suite first before downloading ZIP.', true);
      return;
    }

    try {
      const response = await fetch('/api/download-zip', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          files: generatedData.bundle.files,
          moduleName: generatedData.bundle.moduleName || 'aits_playwright'
        })
      });

      if (!response.ok) throw new Error('ZIP generation failed on server.');

      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${generatedData.bundle.moduleName || 'aits'}_playwright_pom.zip`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
      showToast('ZIP bundle downloaded successfully!');
    } catch (e) {
      showToast(e.message || 'Download failed', true);
    }
  });

  // --- Toast helper ---
  function showToast(msg, isError = false) {
    toastMsg.textContent = msg;
    toast.style.borderColor = isError ? 'var(--accent-rose)' : 'var(--accent-emerald)';
    toast.classList.remove('hidden');

    setTimeout(() => {
      toast.classList.add('hidden');
    }, 3200);
  }
});