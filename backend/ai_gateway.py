import os
import json
import re
import requests

def clean_json_response(raw_text: str) -> str:
    """Extract and sanitize JSON from model output."""
    if not raw_text:
        return ""
    # Strip markdown codeblocks ```json ... ``` or ``` ... ```
    cleaned = re.sub(r"^```(?:json)?\s*", "", raw_text.strip(), flags=re.MULTILINE)
    cleaned = re.sub(r"\s*```$", "", cleaned.strip(), flags=re.MULTILINE)
    
    # Locate first '{' or '[' and matching closing
    start_brace = cleaned.find('{')
    start_bracket = cleaned.find('[')
    
    if start_brace != -1 and (start_bracket == -1 or start_brace < start_bracket):
        end_brace = cleaned.rfind('}')
        if end_brace != -1:
            cleaned = cleaned[start_brace:end_brace+1]
    elif start_bracket != -1:
        end_bracket = cleaned.rfind(']')
        if end_bracket != -1:
            cleaned = cleaned[start_bracket:end_bracket+1]
            
    # Remove trailing commas before closing braces/brackets
    cleaned = re.sub(r",\s*([\]}])", r"\1", cleaned)
    return cleaned.strip()

def generate_text(prompt: str, system_prompt: str = "", config: dict = None, is_json: bool = False) -> str:
    """
    Unified LLM caller supporting GEMINI, OPENAI, GROQ, OLLAMA, and CUSTOM providers.
    Config dictionary can contain:
      - provider: 'GOOGLE' | 'OPENAI' | 'GROQ' | 'OLLAMA' | 'CUSTOM'
      - api_key: string
      - model: string
      - base_url: string (optional)
    """
    if config is None:
        config = {}

    provider = (config.get('provider') or os.getenv('AI_PROVIDER') or 'GOOGLE').upper()
    api_key = config.get('api_key') or os.getenv('AI_API_KEY') or os.getenv('GOOGLE_API_KEY') or os.getenv('OPENAI_API_KEY') or ''
    model = config.get('model') or os.getenv('AI_MODEL') or ('gemini-2.5-flash' if provider == 'GOOGLE' else 'gpt-4o-mini')
    base_url = config.get('base_url') or os.getenv('AI_BASE_URL') or ''

    response_text = ""

    if provider == 'GOOGLE':
        if not api_key:
            raise ValueError("Google Gemini API Key is required. Please set it in UI Settings or GOOGLE_API_KEY environment variable.")
        
        # Default Gemini model fallback
        model_name = model if model else 'gemini-2.5-flash'
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        
        full_content = ""
        if system_prompt:
            full_content += f"SYSTEM INSTRUCTIONS:\n{system_prompt}\n\n"
        full_content += f"USER REQUEST:\n{prompt}"

        payload = {
            "contents": [{
                "parts": [{"text": full_content}]
            }],
            "generationConfig": {
                "temperature": 0.1,
                "topP": 0.95,
                "maxOutputTokens": 8192,
                **({"responseMimeType": "application/json"} if is_json else {})
            }
        }
        
        res = requests.post(url, json=payload, timeout=90)
        if res.status_code != 200:
            err_msg = res.text
            try:
                err_msg = res.json().get('error', {}).get('message', res.text)
            except Exception:
                pass
            raise RuntimeError(f"Gemini API error ({res.status_code}): {err_msg}")
        
        data = res.json()
        try:
            response_text = data['candidates'][0]['content']['parts'][0]['text']
        except (KeyError, IndexError):
            raise RuntimeError("Gemini returned an empty or malformed candidate structure.")

    elif provider in ('OPENAI', 'GROQ', 'CUSTOM', 'LITELLM'):
        endpoint = base_url.rstrip('/') if base_url else (
            'https://api.groq.com/openai/v1' if provider == 'GROQ' else 'https://api.openai.com/v1'
        )
        if not endpoint.endswith('/chat/completions'):
            endpoint = f"{endpoint}/chat/completions"

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}" if api_key else ""
        }

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": model,
            "messages": messages,
            "temperature": 0.1,
            **({"response_format": {"type": "json_object"}} if is_json else {})
        }

        res = requests.post(endpoint, json=payload, headers=headers, timeout=90)
        if res.status_code != 200:
            err_msg = res.text
            try:
                err_msg = res.json().get('error', {}).get('message', res.text)
            except Exception:
                pass
            raise RuntimeError(f"{provider} API error ({res.status_code}): {err_msg}")

        data = res.json()
        try:
            response_text = data['choices'][0]['message']['content']
        except (KeyError, IndexError):
            raise RuntimeError(f"{provider} returned an empty response.")

    elif provider == 'OLLAMA':
        endpoint = (base_url or 'http://localhost:11434').rstrip('/')
        if not endpoint.endswith('/api/generate') and not endpoint.endswith('/api/chat'):
            endpoint = f"{endpoint}/api/chat"

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": model or "llama3",
            "messages": messages,
            "stream": False,
            "options": {"temperature": 0.1},
            **({"format": "json"} if is_json else {})
        }

        res = requests.post(endpoint, json=payload, timeout=120)
        if res.status_code != 200:
            raise RuntimeError(f"Ollama error ({res.status_code}): {res.text}")

        data = res.json()
        response_text = data.get('message', {}).get('content', '')

    else:
        raise ValueError(f"Unsupported AI Provider: {provider}")

    if is_json:
        return clean_json_response(response_text)
    return response_text.strip()
